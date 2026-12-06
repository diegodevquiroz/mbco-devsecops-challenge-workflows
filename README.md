# mbco-devsecops-challenge-workflows

Plataforma DevSecOps corporativa sobre GitHub Actions. Ofrece **reusable workflows** (`workflow_call`), **composite actions** y **plantillas** versionados, para que cada microservicio arme su pipeline sin copiar lógica:

- Cada etapa aplica su gate de seguridad.
- Azure se autentica solo por OIDC.
- Las dependencias van fijadas a SHA.

Consumidores de referencia: [`mbco-devsecops-challenge-app`](https://github.com/diegodevquiroz/mbco-devsecops-challenge-app) (CI, release y deploy) y [`mbco-devsecops-challenge-infra`](https://github.com/diegodevquiroz/mbco-devsecops-challenge-infra) (Terraform y bootstrap de AKS, ejecución manual).

## Arquitectura de la plataforma

```mermaid
flowchart LR
  subgraph CONSUMER[Repos consumidores]
    C1[ci.yml] & C2[release.yml] & C3[deploy-production.yml]
    C4[infra.yml · repo infra]
  end
  subgraph PLATFORM[mbco-devsecops-challenge-workflows @main]
    W1[ci.yml] --> A1[maven-build] & A2[checkov-scan]
    W2[release.yml] --> A1 & A3[docker-build-push]
    W3[helm-deploy.yml] --> A4[aks-connect]
    W5[aks-bootstrap.yml] --> A4
    W4[terraform-apply.yml] --> A5[setup-terraform]
    T[workflows-template/] -. copiar y ajustar .-> CONSUMER
  end
  C1 --> W1
  C2 --> W2
  C3 --> W3
  C4 --> W4 & W5
```

```text
.github/workflows/   reusable workflows (workflow_call) + platform-ci.yml (valida este repo)
actions/             composite actions que usan los reusables
workflows-template/  callers listos para copiar en .github/workflows/ del microservicio (sin lógica)
scripts/             validate.sh + check-contracts.py
```

**Principios:**
- **Sin lógica de microservicio:** nombres de app, clúster, rutas e IDs llegan por inputs.
- **Checkout del consumidor:** los reusables hacen checkout de `github.repository`, que en un `workflow_call` es el repo que llama. Así leen su código, Dockerfile, chart o Terraform.
- **Sin duplicación:** la lógica vive en los reusables y las actions; las plantillas solo pasan inputs.
- **Contratos verificados:** `check-contracts.py` comprueba que cada action la use un workflow, que cada reusable lo use una plantilla y que los inputs coincidan con lo declarado.
- **Composite actions referenciadas por ruta completa** (`diegodevquiroz/mbco-devsecops-challenge-workflows/actions/<x>@main`). Con `./`, la ruta apuntaría al repo del consumidor.

## Workflows reutilizables

| Workflow | Etapa | Jobs | Gate (bloquea si…) |
|---|---|---|---|
| `ci.yml` | CI de PR y `main` | `build`, `sast`, `sca`, `secrets`, `iac` en paralelo | Fallan los tests; CodeQL tiene alertas con `security-severity >=` umbral; Dependency Review encuentra vulnerabilidades `>=` severidad; Trivy detecta un secreto; Checkov tiene un check fallido |
| `release.yml` | Imagen → ACR | `build` → `image` | Trivy encuentra un CVE `CRITICAL`/`HIGH` con fix o un secreto. En ese caso la imagen **no se publica** |
| `helm-deploy.yml` | Despliegue | `deploy` (en el environment indicado) | La imagen no viene por digest, el rollout falla (rollback automático) o falla el E2E: pods, endpoints, HPA, Ingress, HTTP 200 y contenido |
| `terraform-apply.yml` | Infraestructura | `validate` → `plan` → `apply` | Fallan fmt, validate o plan. Apply y destroy esperan la aprobación de `apply-environment` |
| `aks-bootstrap.yml` | Post-AKS | `bootstrap` | No hay acceso al clúster, falla Ingress NGINX o Argo CD, o falta la IP pública |

Artefactos que generan:
- `java-test-results` (ci y release).
- `iac-reports` y `secret-reports` (ci).
- `image-reports` con Trivy y SBOM, y `release-metadata` (release).
- `deployment-evidence` (helm-deploy).

**`terraform-apply` por `action`:**

| `action` | Jobs | Credenciales |
|---|---|---|
| `validate` | fmt -check + validate | Ninguna (apto para PR) |
| `plan` | validate → plan | OIDC en `plan-environment` |
| `apply` | validate → plan → ⏸ `apply-environment` → apply del plan guardado | OIDC |
| `destroy` | validate → plan `-destroy` → ⏸ `apply-environment` → apply | OIDC; nunca automático (lo decide el consumidor) |

El plan binario se guarda en el storage del state, en el contenedor `tfplan`, porque los artefactos de un repo público son descargables. Se borra tras el apply. El state usa backend `azurerm` con locking por lease.

## GitHub Actions personalizadas

| Action | Usada por | Qué hace |
|---|---|---|
| `maven-build` | `ci`, `release` | JDK Temurin, Maven exacto verificado por SHA-512, `mvn verify`, reportes |
| `checkov-scan` | `ci` | Checkov sobre el repo y el chart Helm renderizado, reportes JSON/SARIF y gate |
| `docker-build-push` | `release` | Build, Trivy, SBOM, gate, `az acr login` OIDC, push y digest |
| `aks-connect` | `helm-deploy`, `aks-bootstrap` | `azure/login` OIDC, kubectl, kubelogin, Helm y contexto AKS (Entra ID + Azure RBAC) |
| `setup-terraform` | `terraform-apply` | Terraform exacto y, opcionalmente, `fmt -check` + `validate` |

## Inputs y outputs

Los IDs de Azure (`azure-client-id`, `azure-tenant-id`, `azure-subscription-id`) son **inputs** y vienen de GitHub Variables del consumidor. No son secretos: con OIDC no hay credencial que proteger. Ningún reusable declara `secrets:`.

### `ci.yml`

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `java-version` | no | `21` | Versión de Java (Temurin). |
| `maven-version` | no | `''` | Versión exacta de Maven (X.Y.Z). Vacío = Maven del runner. |
| `codeql-language` | no | `java-kotlin` | Lenguaje de CodeQL (java-kotlin, python, ...). Se analiza con build-mode none. |
| `codeql-fail-on-severity` | no | `7.0` | Bloquea alertas CodeQL con security-severity >= umbral (9.0 critical, 7.0 high, 4.0 medium). |
| `dependency-fail-on-severity` | no | `high` | Severidad mínima que bloquea en Dependency Review (low, moderate, high, critical). |
| `checkov-framework` | no | `''` | Frameworks de Checkov sobre el repo, separados por coma. Vacío = autodetección. |
| `helm-chart` | no | `''` | Chart Helm a renderizar y escanear con Checkov. Vacío = omitir. |
| `helm-values-file` | no | `''` | Valores para renderizar el chart en el escaneo. |
| `trivy-version` | no | `v0.76.2` | Versión de Trivy para el escaneo de secretos. |

### `release.yml`

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `registry` | sí | — | Login server del ACR (ej. myacr.azurecr.io). |
| `image-name` | sí | — | Repositorio de la imagen en el registry, sin tag. |
| `dockerfile` | no | `Dockerfile` | Ruta del Dockerfile. |
| `java-version` | no | `21` | Versión de Java (Temurin). |
| `maven-version` | no | `''` | Versión exacta de Maven (X.Y.Z). Vacío = Maven del runner. |
| `severity` | no | `CRITICAL,HIGH` | Severidades de Trivy que bloquean la publicación. |
| `azure-client-id` | sí | — | Client ID de la identidad de release (AcrPush). |
| `azure-tenant-id` | sí | — | Tenant ID de Entra ID. |
| `azure-subscription-id` | sí | — | Suscripción que contiene el ACR. |

| Output | Descripción |
|---|---|
| `image` | Imagen publicada por digest (registry/name@sha256:...). |
| `digest` | Digest sha256 de la imagen publicada. |

### `helm-deploy.yml`

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `aks-cluster-name` | sí | — | Nombre del clúster AKS. |
| `aks-resource-group` | sí | — | Resource group del clúster AKS. |
| `namespace` | sí | — | Namespace destino (debe existir; lo crea aks-bootstrap). |
| `chart-path` | sí | — | Ruta del chart en el repo consumidor. |
| `release-name` | sí | — | Nombre del release (y de sus recursos). |
| `image` | sí | — | Imagen por digest (registry/name@sha256:...). Se rechazan tags. |
| `ref` | no | `''` | Commit del repo consumidor cuyo chart se despliega. Vacío = github.sha. |
| `environment` | sí | — | GitHub Environment del despliegue (required reviewers). |
| `ingress-path` | no | `/` | Ruta solicitada a través del Ingress en la validación E2E. |
| `expected-content` | no | `''` | Texto que debe contener la respuesta HTTP 200 vía Ingress. Vacío = solo se valida el código. |
| `timeout-seconds` | no | `300` | Timeout del rollout y de cada validación. |
| `values-file` | no | `''` | Archivo de valores adicional del entorno, relativo al repo (p. ej. values-production.yaml). Vacío = solo values.yaml. |
| `azure-client-id` | sí | — | Client ID de la identidad federada (AKS Cluster User + AKS RBAC Writer en el namespace). |
| `azure-tenant-id` | sí | — | Tenant ID de Entra ID. |
| `azure-subscription-id` | sí | — | Suscripción del clúster. |

| Output | Descripción |
|---|---|
| `endpoint` | URL pública validada. |

### `terraform-apply.yml`

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `action` | sí | — | validate \| plan \| apply \| destroy. |
| `working-directory` | sí | — | Directorio raíz del módulo Terraform (con backend "azurerm" parcial). |
| `var-file` | no | `''` | Archivo .tfvars relativo a working-directory. Vacío = ninguno. |
| `state-resource-group` | no | `''` | Resource group del storage del state. Requerido salvo en validate. |
| `state-storage-account` | no | `''` | Storage account del state; también guarda los planes (contenedor tfplan). Requerido salvo en validate. |
| `plan-environment` | no | `''` | GitHub Environment del plan (sin reviewers; fija el subject OIDC). Requerido salvo en validate. |
| `apply-environment` | no | `''` | GitHub Environment del apply/destroy (required reviewers). Requerido en apply y destroy. |
| `terraform-version` | no | `1.17.2` | Versión exacta de Terraform. |
| `azure-client-id` | no | `''` | Client ID de la identidad de infraestructura. Requerido salvo en validate. |
| `azure-tenant-id` | no | `''` | Tenant ID de Entra ID. Requerido salvo en validate. |
| `azure-subscription-id` | no | `''` | Suscripción de destino. Requerido salvo en validate. |

| Output | Descripción |
|---|---|
| `has-changes` | 'true' si el plan contiene cambios (vacío en validate). |

### `aks-bootstrap.yml`

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `aks-cluster-name` | sí | — | Nombre del clúster AKS. |
| `aks-resource-group` | sí | — | Resource group del clúster AKS. |
| `namespace` | sí | — | Namespace de la aplicación a crear. |
| `ingress-nginx-chart-version` | no | `4.15.1` | Versión del chart ingress-nginx. |
| `ingress-dns-label` | no | `''` | DNS label de Azure para la IP pública del Ingress (<label>.<región>.cloudapp.azure.com). Único en la región. Vacío = sin FQDN. |
| `argocd-chart-version` | no | `''` | Versión del chart argo-cd a instalar en el namespace argocd. Vacío = no instalar Argo CD. |
| `argocd-public` | no | `false` | Publica la UI de Argo CD en http(s)://<IP del Ingress>/argocd a través de Ingress NGINX. false = solo port-forward. |
| `argocd-allowed-cidrs` | no | `''` | CIDRs con acceso a la UI pública de Argo CD, separados por coma (p. ej. 203.0.113.10/32). Vacío = cualquier IP. |
| `timeout-seconds` | no | `600` | Timeout de cada verificación en segundos. |
| `environment` | sí | — | GitHub Environment del job (fija el subject OIDC de la identidad de infraestructura). |
| `azure-client-id` | sí | — | Client ID de la identidad federada (AKS RBAC Cluster Admin). |
| `azure-tenant-id` | sí | — | Tenant ID de Entra ID. |
| `azure-subscription-id` | sí | — | Suscripción del clúster. |

| Output | Descripción |
|---|---|
| `ingress-ip` | IP pública del LoadBalancer de Ingress NGINX. |
| `ingress-fqdn` | FQDN de Azure de la IP pública del Ingress, leído del recurso (vacío sin ingress-dns-label). |

### `actions/maven-build`

Instala JDK Temurin y, opcionalmente, una versión exacta de Maven verificada por SHA-512; ejecuta mvn verify y publica tests y cobertura.

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `java-version` | no | `21` | Versión de Java (Temurin). |
| `maven-version` | no | `''` | Versión exacta de Maven (X.Y.Z). Vacío = Maven del runner. |
| `working-directory` | no | `.` | Directorio que contiene el pom.xml. |

### `actions/checkov-scan`

Escanea IaC con Checkov (Terraform, Dockerfile, ...) y, opcionalmente, un chart Helm renderizado. Publica reportes JSON/SARIF y bloquea si algún check falla.

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `directory` | no | `.` | Directorio a escanear. |
| `framework` | no | `''` | Frameworks de Checkov separados por coma (terraform, dockerfile, ...). Vacío = autodetección. |
| `helm-chart` | no | `''` | Chart Helm a renderizar (helm template) y escanear con el framework kubernetes. Vacío = omitir. |
| `helm-values-file` | no | `''` | Archivo de valores para renderizar el chart. Vacío = values.yaml del chart. |
| `skip-checks` | no | `''` | IDs de checks a omitir, separados por coma (preferir skips inline justificados). |
| `checkov-version` | no | `3.4.14` | Versión de Checkov (PyPI). |

### `actions/docker-build-push`

Construye la imagen, la escanea con Trivy (vulnerabilidades con fix y secretos), genera el SBOM y SOLO si pasa el gate la publica en ACR por OIDC. Devuelve la referencia inmutable por digest.

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `registry` | sí | — | Login server del ACR (ej. myacr.azurecr.io). |
| `image-name` | sí | — | Repositorio de la imagen en el registry, sin tag. |
| `image-tag` | no | `''` | Tag de la imagen. Vacío = SHA completo del commit (nunca latest). |
| `context` | no | `.` | Contexto de build de Docker. |
| `dockerfile` | no | `Dockerfile` | Ruta del Dockerfile. |
| `severity` | no | `CRITICAL,HIGH` | Severidades de Trivy que bloquean la publicación. |
| `trivy-version` | no | `v0.76.2` | Versión de Trivy. |
| `client-id` | sí | — | Client ID de la identidad federada con AcrPush (GitHub Variable). |
| `tenant-id` | sí | — | Tenant ID de Entra ID (GitHub Variable). |
| `subscription-id` | sí | — | Suscripción que contiene el ACR (GitHub Variable). |

| Output | Descripción |
|---|---|
| `image` | Referencia inmutable publicada (registry/name@sha256:...). |
| `digest` | Digest sha256 de la imagen publicada. |
| `tag` | Referencia por tag publicada (registry/name:tag), solo informativa. |

### `actions/aks-connect`

Autentica en Azure por OIDC, instala kubectl, kubelogin y Helm, y configura el contexto de un AKS con Entra ID + Azure RBAC.

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `client-id` | sí | — | Client ID de la identidad federada (GitHub Variable). |
| `tenant-id` | sí | — | Tenant ID de Entra ID (GitHub Variable). |
| `subscription-id` | sí | — | Suscripción del clúster (GitHub Variable). |
| `cluster-name` | sí | — | Nombre del clúster AKS. |
| `resource-group` | sí | — | Resource group del clúster AKS. |
| `kubectl-version` | no | `v1.37.3` | Versión de kubectl. |
| `kubelogin-version` | no | `v0.2.22` | Versión de kubelogin (fijada; sin ella la action resuelve "latest" con la API de GitHub). |
| `helm-version` | no | `v4.3.2` | Versión de Helm. |

### `actions/setup-terraform`

Instala una versión exacta de Terraform y, opcionalmente, ejecuta fmt -check y validate (sin backend).

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `terraform-version` | no | `1.17.2` | Versión exacta de Terraform. |
| `working-directory` | no | `.` | Directorio del módulo Terraform para las validaciones. |
| `validate` | no | `true` | Ejecuta terraform fmt -check, init -backend=false y validate ('true' \| 'false'). |

| Output | Descripción |
|---|---|
| `terraform-version` | Versión de Terraform instalada. |

## Permisos

Todos los reusables declaran `permissions: {}` arriba. El caller debe conceder, como máximo, lo que piden sus jobs:

| Workflow | Permisos que debe conceder el caller | Motivo |
|---|---|---|
| `ci.yml` | `contents: read`, `security-events: write` | Publicar CodeQL en Code Scanning |
| `release.yml` | `contents: read`, `id-token: write` | Token OIDC para ACR |
| `helm-deploy.yml` | `contents: read`, `id-token: write` | Token OIDC para AKS |
| `terraform-apply.yml` | `contents: read`, `id-token: write` | Token OIDC para Terraform y el storage del state (no se usa en `validate`) |
| `aks-bootstrap.yml` | `contents: read`, `id-token: write` | Token OIDC para AKS |

Además:
- Nunca se usan `secrets: inherit`, `pull_request_target`, `write-all` ni `continue-on-error` en gates.
- `actions/checkout` usa `persist-credentials: false`.
- Los valores dinámicos entran a `run:` solo por `env:`.

## Dependencias

| Tipo | Versión fijada |
|---|---|
| Actions de terceros | SHA de 40 caracteres con comentario `# vX.Y.Z` (`actions/*`, `azure/*`, `docker/*`, `github/codeql-action`, `hashicorp/setup-terraform`, `aquasecurity/setup-trivy`, `actions/dependency-review-action`) |
| Herramientas | Trivy `v0.76.2`, Checkov `3.4.14`, Terraform `1.17.2`, kubectl `v1.37.3`, kubelogin `v0.2.22`, Helm `v4.3.2`, ingress-nginx chart `4.15.1`, argo-cd chart (input del consumidor; referencia `10.20.4`), Maven exacto (input) |
| Azure | Identidades con federated credentials y roles creados por el repo de infraestructura (ver su `bootstrap/bootstrap.sh`) |
| GitHub | Environments con *Required reviewers* para apply y deploy; GHAS (CodeQL, Dependency Review, Secret Scanning) en el consumidor |

## Versionado

- SemVer con tags `vX.Y.Z` y un tag mayor móvil `v1`, que siguen los consumidores y las referencias internas a `actions/`.
- Un cambio incompatible de contrato (input renombrado o eliminado, permisos nuevos) publica `v2` y nunca mueve `v1`.
- Historial en [`CHANGELOG.md`](CHANGELOG.md).

Publicar una versión requiere autorización explícita:

```bash
git tag -a v1.0.0 -m "v1.0.0" && git tag -fa v1 -m "v1 -> v1.0.0"
git push origin v1.0.0 && git push -f origin v1
```

## Ejemplos de consumo

[`workflows-template/`](workflows-template) contiene callers completos para copiar en `.github/workflows/` y ajustar las líneas `# ajustar`:

| Plantilla | Reusable | Identidad / Variables |
|---|---|---|
| `ci.yml` | `ci.yml` | Ninguna |
| `build-scan-push.yml` | `release.yml` | `AZURE_RELEASE_CLIENT_ID`, `ACR_LOGIN_SERVER` |
| `deploy-aks.yml` | `helm-deploy.yml` | `AZURE_DEPLOY_CLIENT_ID`, `ACR_LOGIN_SERVER` |
| `terraform-apply.yml` | `terraform-apply.yml` + `aks-bootstrap.yml` | `AZURE_INFRA_CLIENT_ID`, `TFSTATE_*` |

Todas usan además `AZURE_TENANT_ID` y `AZURE_SUBSCRIPTION_ID`. Ejemplo mínimo:

```yaml
jobs:
  release:
    uses: diegodevquiroz/mbco-devsecops-challenge-workflows/.github/workflows/release.yml@main
    permissions:
      contents: read
      id-token: write
    with:
      registry: ${{ vars.ACR_LOGIN_SERVER }}
      image-name: my-service
      azure-client-id: ${{ vars.AZURE_RELEASE_CLIENT_ID }}
      azure-tenant-id: ${{ vars.AZURE_TENANT_ID }}
      azure-subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
```

## Estrategia de mantenimiento

- **Validación en cada PR** (`platform-ci.yml` → `./scripts/validate.sh`):
  - actionlint (con shellcheck de los `run:`) sobre workflows y plantillas.
  - shellcheck de `scripts/`.
  - `check-contracts.py`: pins, permisos, inyección, inputs de actions y reusables, uso de cada pieza y documentación en este README.
- **Antes de cambiar un contrato:** actualizar en el mismo PR este README, `CHANGELOG.md`, las plantillas y avisar a los consumidores.
- **Actualizar dependencias:** verificar el SHA nuevo con `git ls-remote https://github.com/<owner>/<repo> refs/tags/<tag>` y actualizar el comentario de versión.
- **Antes de agregar algo:** evaluar si basta con un input en un workflow existente. No se agregan workflows, actions ni docs que nadie use.

```bash
./scripts/validate.sh   # requiere actionlint, shellcheck, python3 + pyyaml
```
