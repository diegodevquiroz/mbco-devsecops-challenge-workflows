# Reusable Workflows

Contratos de los reusable workflows de la plataforma. Las tablas se obtuvieron del código (`on.workflow_call`) y `scripts/check-contracts.py` falla si un input, secret u output deja de estar documentado aquí.

> `your-org` es un placeholder: reemplácelo por el owner real del repositorio central. Fije siempre una versión (`@v1`, `@v1.2.0` o un SHA). Ver [versioning.md](versioning.md).

## Reglas comunes

- **Ubicación:** `.github/workflows/<nombre>.yml` (GitHub no admite subdirectorios).
- **Referencia remota:** `uses: your-org/mbco-devsecops-challenge-workflows/.github/workflows/<nombre>.yml@<ref>` a nivel de **job** (no de step).
- **Runner:** `ubuntu-latest` (GitHub-hosted) en todos los jobs.
- **Permisos:** cada workflow declara `permissions: {}` a nivel superior y permisos mínimos por job. El job llamador **debe conceder al menos** los permisos indicados; un reusable workflow no puede elevar permisos por encima de los del llamador.
- **Secretos:** siempre explícitos. `secrets: inherit` está prohibido por la política de la plataforma.
- **Autenticación Azure:** OIDC / Workload Identity Federation (`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`). No existe ningún client secret en los contratos. Ver [azure-oidc.md](azure-oidc.md).
- **Composición interna:** los orquestadores llaman a los atómicos con `./.github/workflows/<x>.yml`, que GitHub resuelve dentro de este repositorio y en el **mismo commit** que el orquestador.
- **Independencia de las composite actions:** los reusable workflows no usan `./actions/*` porque, ejecutados desde otro repositorio, `./` apunta al workspace del consumidor (ver ADR-003 en [architecture.md](architecture.md)).

## Catálogo

| Workflow | Tipo | Propósito |
|---|---|---|
| [`java-build.yml`](#java-build) | Atómico | Build y tests Maven, versión del proyecto y reportes. |
| [`security-scan.yml`](#security-scan) | Atómico | SCA + secretos (Trivy fs) e IaC (Checkov, incluido el chart Helm renderizado) con política por severidad. |
| [`codeql.yml`](#codeql) | Atómico | SAST con CodeQL y gate por `security-severity`. |
| [`dependency-review.yml`](#dependency-review) | Atómico | SCA de Pull Requests con Dependency Review. |
| [`docker-build-push.yml`](#docker-build-push) | Atómico | Build → escaneo → SBOM → gate → push a ACR. Devuelve el digest. |
| [`deploy-aks.yml`](#deploy-aks) | Atómico | Despliegue en AKS (Helm por digest, manifiestos o Deployment generado) con rollback. |
| [`aks-bootstrap.yml`](#aks-bootstrap) | Atómico | `kubectl get nodes`, Ingress NGINX (Helm) y namespace con Pod Security Admission. |
| [`validate-deployment.yml`](#validate-deployment) | Atómico | Rollout, pods Ready, endpoints, HPA, prueba HTTP vía Ingress y evidencias. |
| [`terraform-plan.yml`](#terraform-plan) | Atómico | fmt, init, validate y plan; publica el plan. |
| [`terraform-apply.yml`](#terraform-apply) | Atómico | Aplica el plan guardado de la misma ejecución. |
| [`pull-request.yml`](#pull-request) | Orquestador | Validación de PR: build + CodeQL + Dependency Review + IaC. |
| [`build-scan-push.yml`](#build-scan-push) | Orquestador | Build + seguridad + imagen escaneada publicada. |
| [`deploy-validate.yml`](#deploy-validate) | Orquestador | Despliegue + validación en AKS. |
| [`infra.yml`](#infra) | Orquestador | IaC scan + plan + apply opcional con aprobación. |

`platform-ci.yml` **no** es reutilizable: es el workflow ejecutable que valida este repositorio.

---

## java-build

**Ubicación:** `.github/workflows/java-build.yml` · **Permisos del llamador:** `contents: read`

Compila y prueba con `mvn -B -ntp <maven-args> <maven-goals>` y caché de `~/.m2`. Si se indica `maven-version`, descarga Maven desde `archive.apache.org` y verifica su SHA-512. Publica los reportes de Surefire y, con `test-coverage`, el reporte JaCoCo.

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `java-version` | string | no | `21` | Versión de Java (actions/setup-java). |
| `java-distribution` | string | no | `temurin` | Distribución del JDK (temurin, zulu, corretto, ...). |
| `maven-version` | string | no | `''` | Versión exacta de Maven (X.Y.Z). Vacío usa el Maven preinstalado del runner. |
| `working-directory` | string | no | `.` | Directorio que contiene el pom.xml. |
| `maven-goals` | string | no | `verify` | Goals de Maven a ejecutar. |
| `maven-args` | string | no | `''` | Argumentos adicionales para Maven (por ejemplo -Pci -DskipITs). |
| `test-coverage` | boolean | no | `true` | Publica el reporte JaCoCo (target/site/jacoco) como artefacto. |
| `artifact-prefix` | string | no | `java` | Prefijo de los artefactos publicados (debe ser único por ejecución). |
| `artifact-retention-days` | number | no | `7` | Días de retención de los artefactos. |
| `upload-package` | boolean | no | `false` | Publica el paquete (target/*.jar) como artefacto <artifact-prefix>-package. |

| Output | Descripción |
|---|---|
| `project-version` | Valor de project.version del pom.xml. |
| `test-results-artifact` | Nombre del artefacto con los reportes de Surefire. |

**Dependencias:** `actions/checkout`, `actions/setup-java`, `actions/upload-artifact`.
**Restricciones:** el reporte de cobertura requiere que el `pom.xml` configure `jacoco-maven-plugin` con el goal `report` en una fase alcanzada por `maven-goals`. Si el workflow se llama varias veces en la misma ejecución, `artifact-prefix` debe ser distinto en cada llamada.

```yaml
jobs:
  build:
    permissions:
      contents: read
    uses: your-org/mbco-devsecops-challenge-workflows/.github/workflows/java-build.yml@v1
    with:
      java-version: '21'
      maven-args: -Pci
```

## security-scan

**Ubicación:** `.github/workflows/security-scan.yml` · **Permisos del llamador:** `contents: read`

- **SCA + secret scanning:** `trivy fs --scanners vuln,secret` sobre `working-directory`.
- **IaC:** Checkov (versión fijada desde PyPI) sobre `iac-directory`.
- Publica JSON y SARIF en el artefacto `<artifact-prefix>-reports` (30 días) y escribe un resumen en el job.
- **Política:** con `fail-on-findings: true`, falla si hay hallazgos de Trivy con la severidad indicada o checks fallidos de Checkov. Los reportes se suben **antes** de aplicar la política.

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `working-directory` | string | no | `.` | Directorio a analizar con Trivy (dependencias y secretos). |
| `scan-filesystem` | boolean | no | `true` | Ejecuta Trivy fs (vulnerabilidades de dependencias y secretos). |
| `scan-iac` | boolean | no | `false` | Ejecuta Checkov sobre iac-directory. |
| `iac-directory` | string | no | `''` | Directorio IaC para Checkov. Vacío usa working-directory. |
| `severity` | string | no | `CRITICAL,HIGH` | Severidades de Trivy que se reportan y bloquean. |
| `ignore-unfixed` | boolean | no | `true` | Ignora vulnerabilidades sin versión corregida disponible. |
| `checkov-skip-checks` | string | no | `''` | IDs de checks de Checkov a omitir, separados por coma (documentar la excepción). |
| `fail-on-findings` | boolean | no | `true` | Falla el job si hay hallazgos (política bloqueante). |
| `trivy-version` | string | no | `v0.76.2` | Versión de Trivy. |
| `checkov-version` | string | no | `3.4.14` | Versión de Checkov (PyPI). |
| `artifact-prefix` | string | no | `security` | Prefijo del artefacto de reportes (debe ser único por ejecución). |
| `iac-framework` | string | no | `''` | Frameworks de Checkov separados por coma (terraform, dockerfile, ...). Vacío = autodetección. |
| `helm-chart` | string | no | `''` | Ruta de un chart Helm a renderizar (helm template) y escanear con Checkov (framework kubernetes). Vacío = omitir. |
| `helm-values-file` | string | no | `''` | Archivo de valores para renderizar helm-chart (p. ej. ci/scan-values.yaml dentro del chart). Vacío = values.yaml. |

| Output | Descripción |
|---|---|
| `trivy-findings` | Número de vulnerabilidades y secretos encontrados por Trivy. |
| `checkov-failed` | Número de checks fallidos en Checkov. |

**Dependencias:** `aquasecurity/setup-trivy`, `actions/setup-python`, Checkov (PyPI), `actions/upload-artifact`.
**Restricciones:** no sube SARIF a Code Scanning (requiere `security-events: write` y, en repos privados, GitHub Code Security). Ver [security.md](security.md#code-scanning-y-sarif).

```yaml
jobs:
  security:
    permissions:
      contents: read
    uses: your-org/mbco-devsecops-challenge-workflows/.github/workflows/security-scan.yml@v1
    with:
      scan-iac: true
      iac-directory: infra
```

## docker-build-push

**Ubicación:** `.github/workflows/docker-build-push.yml` · **Permisos del llamador:** `contents: read`, `id-token: write`

Flujo: valida los inputs → build local (`load: true`) → Trivy → SBOM CycloneDX → **gate** → login → `docker push` → digest. Si la política falla, la imagen **no se publica**.

- `image-name` es el repositorio dentro del registry (`team/app`), sin registry ni tag. Si se incluye el prefijo `registry-url/`, se elimina.
- `auth-method: azure-oidc` usa `azure/login` + `az acr login` (la identidad necesita `AcrPush` en el ACR). `credentials` usa `REGISTRY_USERNAME` y `REGISTRY_PASSWORD`.

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `image-name` | string | sí | — | Repositorio de la imagen dentro del registry, sin registry ni tag (ej. team/app). |
| `registry-url` | string | sí | — | Login server del registry (ej. myacr.azurecr.io). |
| `image-tag` | string | no | `''` | Tag de la imagen. Vacío usa sha-<7 caracteres del commit>. |
| `working-directory` | string | no | `.` | Contexto de build de Docker. |
| `dockerfile` | string | no | `Dockerfile` | Ruta del Dockerfile relativa a working-directory. |
| `build-args` | string | no | `''` | Build args, uno por línea (KEY=VALUE). No usar para secretos. |
| `push` | boolean | no | `true` | Publica la imagen si pasa los controles. false = solo build y escaneo. |
| `auth-method` | string | no | `azure-oidc` | Autenticación al registry: azure-oidc (ACR vía Workload Identity Federation) o credentials. |
| `scan-image` | boolean | no | `true` | Escanea la imagen con Trivy antes de publicarla. |
| `severity` | string | no | `CRITICAL,HIGH` | Severidades que se reportan y bloquean. |
| `ignore-unfixed` | boolean | no | `true` | Ignora vulnerabilidades sin versión corregida disponible. |
| `fail-on-findings` | boolean | no | `true` | Bloquea el push si hay hallazgos. |
| `generate-sbom` | boolean | no | `true` | Genera un SBOM CycloneDX de la imagen como artefacto. |
| `trivy-version` | string | no | `v0.76.2` | Versión de Trivy. |
| `artifact-prefix` | string | no | `image` | Prefijo del artefacto de reportes (debe ser único por ejecución). |

| Secret | Requerido | Descripción |
|---|---|---|
| `AZURE_CLIENT_ID` | no | Client ID de la identidad federada (auth-method=azure-oidc). |
| `AZURE_TENANT_ID` | no | Tenant ID de Entra ID (auth-method=azure-oidc). |
| `AZURE_SUBSCRIPTION_ID` | no | Suscripción que contiene el ACR (auth-method=azure-oidc). |
| `REGISTRY_USERNAME` | no | Usuario del registry (auth-method=credentials). |
| `REGISTRY_PASSWORD` | no | Password o token del registry (auth-method=credentials). |

| Output | Descripción |
|---|---|
| `image` | Referencia completa por tag (registry/name:tag). |
| `image-digest` | Digest sha256 de la imagen publicada (vacío si push=false). |
| `image-ref-digest` | Referencia inmutable registry/name@sha256:... (vacío si push=false). Úsela para desplegar. |

**Dependencias:** `docker/setup-buildx-action`, `docker/build-push-action`, `aquasecurity/setup-trivy`, `azure/login`, `docker/login-action`, Azure CLI (preinstalado en `ubuntu-latest`).
**Restricciones:** `id-token: write` es necesario aunque se use `credentials`, porque los permisos de un reusable workflow son estáticos. No genera attestations de provenance (ver Roadmap en el README).

```yaml
jobs:
  image:
    permissions:
      contents: read
      id-token: write
    uses: your-org/mbco-devsecops-challenge-workflows/.github/workflows/docker-build-push.yml@v1
    with:
      image-name: hello-service
      registry-url: ${{ vars.ACR_LOGIN_SERVER }}
    secrets:
      AZURE_CLIENT_ID: ${{ secrets.AZURE_CLIENT_ID }}
      AZURE_TENANT_ID: ${{ secrets.AZURE_TENANT_ID }}
      AZURE_SUBSCRIPTION_ID: ${{ secrets.AZURE_SUBSCRIPTION_ID }}
```

## deploy-aks

**Ubicación:** `.github/workflows/deploy-aks.yml` · **Permisos del llamador:** `contents: read`, `id-token: write`

- **Modo Helm** (`chart-path` + `release-name`): `helm upgrade --install --wait --rollback-on-failure` inyectando `image.repository` e `image.digest`. Exige `image=registry/name@sha256:<digest>` (rechaza tags) y no crea namespaces (deben existir; ver `aks-bootstrap`). `ref` permite desplegar el chart del commit exacto que generó la imagen.
- **Modo manifiestos** (`manifests-path`): `kubectl apply -k` si hay `kustomization.yaml`; si no, `kubectl apply -f`. Después ejecuta `kubectl set image deployment/<deployment-name> <container-name>=<image>`.
- **Modo generado** (por defecto): un Deployment mínimo con `seccompProfile: RuntimeDefault`, `allowPrivilegeEscalation: false`, `capabilities.drop: [ALL]`, `automountServiceAccountToken: false` y requests/limits.
- Valida los nombres DNS-1123 y avisa si la imagen no se despliega por digest.
- Si falla, muestra un diagnóstico (describe, pods, events, logs) y, con `rollback-on-failure`, ejecuta `kubectl rollout undo`.

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `aks-cluster-name` | string | sí | — | Nombre del clúster AKS. |
| `aks-resource-group` | string | sí | — | Resource group del clúster AKS. |
| `image` | string | sí | — | Referencia completa de la imagen. Preferir registry/name@sha256:... (inmutable). |
| `namespace` | string | sí | — | Namespace de Kubernetes. |
| `deployment-name` | string | no | `app-deployment` | Nombre del Deployment. |
| `container-name` | string | no | `app` | Nombre del contenedor dentro del Deployment. |
| `container-port` | number | no | `8080` | Puerto del contenedor (modo generado). |
| `replicas` | number | no | `1` | Réplicas (modo generado). |
| `manifests-path` | string | no | `''` | Directorio o archivo de manifiestos del repo consumidor. Vacío usa el modo generado. |
| `create-namespace` | boolean | no | `true` | Crea el namespace si no existe. |
| `environment` | string | no | `''` | GitHub Environment del job (aprobaciones). Vacío = sin environment. |
| `timeout-seconds` | number | no | `300` | Timeout del rollout en segundos. |
| `rollback-on-failure` | boolean | no | `true` | Ejecuta kubectl rollout undo si el rollout falla. |
| `use-kubelogin` | boolean | no | `false` | Usa kubelogin (clústeres con Entra ID / Azure RBAC y cuentas locales deshabilitadas). |
| `kubectl-version` | string | no | `v1.37.3` | Versión de kubectl. |
| `chart-path` | string | no | `''` | Chart Helm del repo consumidor. Si se indica, se ejecuta helm upgrade --install con image.repository/image.digest. |
| `release-name` | string | no | `''` | Nombre del release Helm (modo Helm). |
| `helm-values-file` | string | no | `''` | Archivo de valores adicional para el chart (modo Helm). Vacío = values.yaml del chart. |
| `helm-version` | string | no | `v4.3.2` | Versión de Helm (modo Helm). |
| `ref` | string | no | `''` | Commit/ref del repo consumidor a desplegar (manifiestos o chart). Vacío = github.sha. |

| Secret | Requerido | Descripción |
|---|---|---|
| `AZURE_CLIENT_ID` | sí | Client ID de la identidad federada. |
| `AZURE_TENANT_ID` | sí | Tenant ID de Entra ID. |
| `AZURE_SUBSCRIPTION_ID` | sí | Suscripción del clúster. |

**Dependencias:** `azure/login`, `azure/setup-kubectl`, `azure/use-kubelogin` (opcional), `azure/aks-set-context`.
**Restricciones:** la identidad necesita un rol que le permita obtener credenciales del clúster (p. ej. *Azure Kubernetes Service Cluster User Role*) y permisos RBAC en el namespace. El modo generado no fija `runAsNonRoot`, porque las imágenes con `USER` no numérico fallan esa verificación; se recomienda un UID numérico (ver [standards.md](standards.md)).

## validate-deployment

**Ubicación:** `.github/workflows/validate-deployment.yml` · **Permisos del llamador:** `contents: read`, `id-token: write`

Ejecuta `kubectl rollout status`, compara las réplicas y los pods `Ready` con los deseados y, según los inputs, valida los endpoints del Service, el HPA y una petición HTTP real a través del Ingress (código y contenido esperados, con reintentos). Siempre sube un artefacto de evidencias (`evidence-artifact`). Health checks adicionales:

- `health-check-path`: dentro del clúster mediante `kubectl port-forward` (no necesita Ingress ni IP pública).
- `health-check-url`: un endpoint público desde el runner.

Si falla, muestra describe, events y logs.

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `aks-cluster-name` | string | sí | — | Nombre del clúster AKS. |
| `aks-resource-group` | string | sí | — | Resource group del clúster AKS. |
| `namespace` | string | sí | — | Namespace de Kubernetes. |
| `deployment-name` | string | no | `app-deployment` | Nombre del Deployment. |
| `timeout-seconds` | number | no | `300` | Timeout de cada verificación en segundos. |
| `health-check-path` | string | no | `''` | Ruta HTTP verificada dentro del clúster vía kubectl port-forward (ej. /health). Vacío = omitir. |
| `container-port` | number | no | `8080` | Puerto del contenedor usado por el port-forward. |
| `health-check-url` | string | no | `''` | URL pública opcional a verificar desde el runner (ej. https://app.example.com/health). Vacío = omitir. |
| `use-kubelogin` | boolean | no | `false` | Usa kubelogin (clústeres con Entra ID / Azure RBAC). |
| `kubectl-version` | string | no | `v1.37.3` | Versión de kubectl. |
| `service-name` | string | no | `''` | Service a validar (debe tener endpoints listos). Vacío = omitir. |
| `check-hpa` | boolean | no | `false` | Valida que exista un HPA con el nombre del Deployment y muestra min/max/réplicas. |
| `ingress-name` | string | no | `''` | Ingress cuya IP/hostname público se resuelve para la prueba HTTP end-to-end. Vacío = omitir. |
| `ingress-path` | string | no | `/` | Ruta solicitada a través del Ingress. |
| `expected-status` | number | no | `200` | Código HTTP esperado en la prueba vía Ingress. |
| `expected-content` | string | no | `''` | Texto que debe contener la respuesta vía Ingress. Vacío = no se valida el cuerpo. |
| `evidence-artifact` | string | no | `deployment-evidence` | Nombre del artefacto con las evidencias de la validación (único por ejecución). |

| Secret | Requerido | Descripción |
|---|---|---|
| `AZURE_CLIENT_ID` | sí | Client ID de la identidad federada. |
| `AZURE_TENANT_ID` | sí | Tenant ID de Entra ID. |
| `AZURE_SUBSCRIPTION_ID` | sí | Suscripción del clúster. |

| Output | Descripción |
|---|---|
| `ready-replicas` | Réplicas listas al finalizar la validación. |
| `endpoint` | URL pública validada a través del Ingress (vacío si ingress-name no se indicó). |

## terraform-plan

**Ubicación:** `.github/workflows/terraform-plan.yml` · **Permisos del llamador:** `contents: read`, `id-token: write`

Ejecuta `fmt -check -recursive`, `init` (con `backend-config` línea a línea), `validate` y `plan -detailed-exitcode -out=tfplan`. Autentica el provider `azurerm` y el backend con OIDC (`ARM_USE_OIDC=true`). Publica `tfplan` y `.terraform.lock.hcl` como artefacto y el plan en texto (truncado) en el resumen.

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `working-directory` | string | no | `.` | Directorio raíz del módulo Terraform. |
| `terraform-version` | string | no | `1.17.2` | Versión exacta de Terraform. |
| `backend-config` | string | no | `''` | Configuración parcial del backend, una entrada key=value por línea. Vacío = backend definido en código. |
| `var-file` | string | no | `''` | Archivo .tfvars relativo a working-directory. Vacío = ninguno. |
| `plan-artifact-name` | string | no | `terraform-plan` | Nombre del artefacto con el plan (único por ejecución). |
| `artifact-retention-days` | number | no | `1` | Retención del artefacto del plan. El plan puede contener valores sensibles; mantener bajo. |

| Secret | Requerido | Descripción |
|---|---|---|
| `AZURE_CLIENT_ID` | sí | Client ID de la identidad federada. |
| `AZURE_TENANT_ID` | sí | Tenant ID de Entra ID. |
| `AZURE_SUBSCRIPTION_ID` | sí | Suscripción de destino (ARM_SUBSCRIPTION_ID). |

| Output | Descripción |
|---|---|
| `has-changes` | 'true' si el plan contiene cambios, 'false' si no. |
| `plan-artifact-name` | Nombre del artefacto publicado con el plan. |

**Restricciones:**
- **Backend remoto obligatorio** si se va a aplicar. Con estado local, el apply se ejecuta en otro runner que no tiene el estado.
- El plan binario puede contener valores sensibles en claro. Por eso la retención por defecto es de 1 día, y el artefacto lo puede leer cualquiera con acceso de lectura al repositorio.
- Los PR desde forks no reciben secretos ni token OIDC, así que el plan fallará en ellos.

## terraform-apply

**Ubicación:** `.github/workflows/terraform-apply.yml` · **Permisos del llamador:** `contents: read`, `id-token: write`

Descarga el plan de la **misma ejecución** y ejecuta `terraform apply tfplan`. Nunca vuelve a planificar; Terraform rechaza un plan obsoleto. Lleva una `concurrency` por repositorio/directorio/environment sin cancelación.

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `working-directory` | string | no | `.` | Directorio raíz del módulo Terraform (el mismo usado en el plan). |
| `terraform-version` | string | no | `1.17.2` | Versión exacta de Terraform (la misma usada en el plan). |
| `backend-config` | string | no | `''` | Configuración parcial del backend, una entrada key=value por línea (la misma usada en el plan). |
| `plan-artifact-name` | string | no | `terraform-plan` | Artefacto publicado por terraform-plan.yml. |
| `environment` | string | no | `''` | GitHub Environment del job (aprobaciones). Vacío = sin environment. |

| Secret | Requerido | Descripción |
|---|---|---|
| `AZURE_CLIENT_ID` | sí | Client ID de la identidad federada. |
| `AZURE_TENANT_ID` | sí | Tenant ID de Entra ID. |
| `AZURE_SUBSCRIPTION_ID` | sí | Suscripción de destino (ARM_SUBSCRIPTION_ID). |

**Restricciones:** `terraform-version`, `working-directory` y `backend-config` deben coincidir con los del plan. Las aprobaciones con `environment` dependen del plan de GitHub (ver [security.md](security.md#compatibilidad-con-github-free)).

## pull-request

**Ubicación:** `.github/workflows/pull-request.yml` · **Permisos del llamador:** `contents: read`, `security-events: write` (CodeQL) · **Compone:** `java-build.yml`, `codeql.yml`, `dependency-review.yml`, `security-scan.yml`

No usa credenciales cloud ni publica nada, así que se puede ejecutar en PRs desde forks con el token de solo lectura.

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `run-java-build` | boolean | no | `true` | Ejecuta el build y tests Maven. |
| `java-version` | string | no | `21` | Versión de Java. |
| `maven-version` | string | no | `''` | Versión exacta de Maven (X.Y.Z). Vacío = Maven del runner. |
| `working-directory` | string | no | `.` | Directorio del proyecto. |
| `scan-iac` | boolean | no | `false` | Ejecuta Checkov sobre iac-directory. |
| `iac-directory` | string | no | `''` | Directorio IaC para Checkov. |
| `severity` | string | no | `CRITICAL,HIGH` | Severidades que bloquean. |
| `fail-on-findings` | boolean | no | `true` | Falla si hay hallazgos de seguridad. |
| `run-codeql` | boolean | no | `true` | Ejecuta SAST con CodeQL (requiere security-events write en el llamador). |
| `codeql-language` | string | no | `java-kotlin` | Lenguaje de CodeQL. |
| `codeql-fail-on-severity` | string | no | `7.0` | Umbral de security-severity de CodeQL que bloquea ('none' = no bloquea). |
| `run-dependency-review` | boolean | no | `true` | Ejecuta Dependency Review (solo en eventos pull_request). |
| `dependency-review-fail-on-severity` | string | no | `high` | Severidad mínima de Dependency Review que bloquea. |
| `scan-filesystem` | boolean | no | `true` | Ejecuta Trivy fs (SCA y secretos). Desactivar si Dependency Review y Secret Scanning cubren la necesidad. |
| `iac-framework` | string | no | `''` | Frameworks de Checkov separados por coma. Vacío = autodetección. |
| `helm-chart` | string | no | `''` | Chart Helm a renderizar y escanear con Checkov. Vacío = omitir. |
| `helm-values-file` | string | no | `''` | Valores para renderizar helm-chart. |

| Output | Descripción |
|---|---|
| `project-version` | project.version del pom.xml (vacío si run-java-build=false). |

```yaml
on:
  pull_request:
    branches: [main]
jobs:
  pr:
    permissions:
      contents: read
    uses: your-org/mbco-devsecops-challenge-workflows/.github/workflows/pull-request.yml@v1
    with:
      java-version: '21'
```

## build-scan-push

**Ubicación:** `.github/workflows/build-scan-push.yml` · **Permisos del llamador:** `contents: read`, `id-token: write` · **Compone:** `java-build.yml`, `security-scan.yml`, `docker-build-push.yml`

El job `image` solo se ejecuta si el build (o su omisión con `run-java-build: false`) y el escaneo terminan sin fallos.

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `run-java-build` | boolean | no | `true` | Ejecuta el build y tests Maven antes de la imagen. |
| `java-version` | string | no | `21` | Versión de Java. |
| `maven-version` | string | no | `''` | Versión exacta de Maven (X.Y.Z). Vacío = Maven del runner. |
| `working-directory` | string | no | `.` | Directorio del proyecto y contexto de build Docker. |
| `image-name` | string | sí | — | Repositorio de la imagen dentro del registry (sin registry ni tag). |
| `registry-url` | string | sí | — | Login server del registry (ej. myacr.azurecr.io). |
| `image-tag` | string | no | `''` | Tag de la imagen. Vacío = sha-<commit corto>. |
| `dockerfile` | string | no | `Dockerfile` | Dockerfile relativo a working-directory. |
| `push` | boolean | no | `true` | Publica la imagen si pasa los controles. |
| `auth-method` | string | no | `azure-oidc` | azure-oidc o credentials. |
| `scan-image` | boolean | no | `true` | Escanea la imagen antes de publicarla. |
| `severity` | string | no | `CRITICAL,HIGH` | Severidades que bloquean. |
| `fail-on-findings` | boolean | no | `true` | Bloquea el pipeline si hay hallazgos. |
| `run-security-scan` | boolean | no | `true` | Ejecuta security-scan (Trivy fs) antes de la imagen. Desactivar si los gates de PR ya cubren SCA/secretos (Trivy image escanea igualmente las dependencias empaquetadas). |

| Secret | Requerido | Descripción |
|---|---|---|
| `AZURE_CLIENT_ID` | no | Ver workflow atómico |
| `AZURE_TENANT_ID` | no | Ver workflow atómico |
| `AZURE_SUBSCRIPTION_ID` | no | Ver workflow atómico |
| `REGISTRY_USERNAME` | no | Ver workflow atómico |
| `REGISTRY_PASSWORD` | no | Ver workflow atómico |

| Output | Descripción |
|---|---|
| `project-version` | project.version del pom.xml. |
| `image` | registry/name:tag |
| `image-digest` | sha256 de la imagen publicada. |
| `image-ref-digest` | registry/name@sha256:... (referencia inmutable para desplegar). |

Los secrets de este orquestador se pasan sin cambios a `docker-build-push.yml`: los de Azure se usan con `auth-method: azure-oidc` y los de registry con `credentials`.

## deploy-validate

**Ubicación:** `.github/workflows/deploy-validate.yml` · **Permisos del llamador:** `contents: read`, `id-token: write` · **Compone:** `deploy-aks.yml`, `validate-deployment.yml`

`environment` se aplica solo al job de despliegue, de modo que la aprobación ocurre una vez.

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `aks-cluster-name` | string | sí | — | Nombre del clúster AKS. |
| `aks-resource-group` | string | sí | — | Resource group del clúster AKS. |
| `image` | string | sí | — | Imagen a desplegar; preferir registry/name@sha256:... |
| `namespace` | string | sí | — | Namespace de Kubernetes. |
| `deployment-name` | string | no | `app-deployment` | Nombre del Deployment. |
| `container-name` | string | no | `app` | Nombre del contenedor. |
| `container-port` | number | no | `8080` | Puerto del contenedor. |
| `replicas` | number | no | `1` | Réplicas (modo generado). |
| `manifests-path` | string | no | `''` | Manifiestos del repo consumidor. Vacío = Deployment generado. |
| `environment` | string | no | `''` | GitHub Environment del despliegue (aprobaciones). Vacío = sin environment. |
| `health-check-path` | string | no | `''` | Ruta HTTP verificada vía port-forward (ej. /health). Vacío = omitir. |
| `health-check-url` | string | no | `''` | URL pública opcional a verificar. Vacío = omitir. |
| `timeout-seconds` | number | no | `300` | Timeout de rollout y verificaciones. |
| `use-kubelogin` | boolean | no | `false` | Usa kubelogin (Entra ID / Azure RBAC). |
| `chart-path` | string | no | `''` | Chart Helm del repo consumidor (modo Helm). Vacío = manifiestos o Deployment generado. |
| `release-name` | string | no | `''` | Nombre del release Helm. |
| `helm-values-file` | string | no | `''` | Archivo de valores adicional para el chart. |
| `ref` | string | no | `''` | Commit/ref del repo consumidor a desplegar. Vacío = github.sha. |
| `service-name` | string | no | `''` | Service a validar (endpoints listos). Vacío = omitir. |
| `check-hpa` | boolean | no | `false` | Valida el HPA del Deployment. |
| `ingress-name` | string | no | `''` | Ingress usado para la prueba HTTP end-to-end. Vacío = omitir. |
| `ingress-path` | string | no | `/` | Ruta solicitada a través del Ingress. |
| `expected-content` | string | no | `''` | Texto que debe contener la respuesta vía Ingress. |

| Secret | Requerido | Descripción |
|---|---|---|
| `AZURE_CLIENT_ID` | sí | Ver workflow atómico |
| `AZURE_TENANT_ID` | sí | Ver workflow atómico |
| `AZURE_SUBSCRIPTION_ID` | sí | Ver workflow atómico |

| Output | Descripción |
|---|---|
| `ready-replicas` | Réplicas listas tras la validación. |
| `endpoint` | URL pública validada a través del Ingress. |

## infra

**Ubicación:** `.github/workflows/infra.yml` · **Permisos del llamador:** `contents: read`, `id-token: write` · **Compone:** `security-scan.yml`, `terraform-plan.yml`, `terraform-apply.yml`

`apply` es `false` por defecto (*secure by default*). El apply solo se ejecuta si `apply: true`, el plan terminó bien y `has-changes == 'true'`.

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `working-directory` | string | sí | — | Directorio raíz del módulo Terraform. |
| `terraform-version` | string | no | `1.17.2` | Versión exacta de Terraform. |
| `backend-config` | string | no | `''` | Configuración parcial del backend (key=value por línea). |
| `var-file` | string | no | `''` | Archivo .tfvars relativo a working-directory. |
| `scan-iac` | boolean | no | `true` | Ejecuta Checkov antes del plan. |
| `checkov-skip-checks` | string | no | `''` | Checks de Checkov a omitir (coma). Documente cada excepción. |
| `fail-on-iac-findings` | boolean | no | `true` | Bloquea el plan si Checkov reporta fallos. |
| `apply` | boolean | no | `false` | Aplica el plan si contiene cambios. Por defecto false. |
| `environment` | string | no | `''` | GitHub Environment del apply (aprobaciones). Vacío = sin environment. |

| Secret | Requerido | Descripción |
|---|---|---|
| `AZURE_CLIENT_ID` | sí | Ver workflow atómico |
| `AZURE_TENANT_ID` | sí | Ver workflow atómico |
| `AZURE_SUBSCRIPTION_ID` | sí | Ver workflow atómico |

| Output | Descripción |
|---|---|
| `has-changes` | 'true' si el plan contiene cambios. |

## codeql

**Ubicación:** `.github/workflows/codeql.yml` · **Permisos del llamador:** `contents: read`, `security-events: write`

- SAST con GitHub CodeQL (gratuito en repos públicos; en privados requiere GitHub Code Security). Sube los resultados a **Security > Code scanning**.
- **Gate:** CodeQL no falla por sí mismo; el step final cruza el SARIF con la `security-severity` de cada regla y falla si hay alertas `>= fail-on-severity` (7.0 = high).
- `build-mode: none` analiza Java sin compilar; `autobuild` instala el JDK y compila.

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `language` | string | no | `java-kotlin` | Lenguaje de CodeQL (java-kotlin, javascript-typescript, python, ...). |
| `build-mode` | string | no | `none` | Modo de build de CodeQL: none, autobuild o manual (manual no está soportado por este workflow). |
| `java-version` | string | no | `21` | Versión de Java instalada para build-mode autobuild. |
| `queries` | string | no | `security-extended` | Suites de consultas (security-extended, security-and-quality). |
| `fail-on-severity` | string | no | `7.0` | Bloquea si hay alertas con security-severity >= este umbral (CVSS: 9.0 critical, 7.0 high, 4.0 medium). 'none' = no bloquea. |

```yaml
jobs:
  sast:
    permissions:
      contents: read
      security-events: write
    uses: your-org/mbco-devsecops-challenge-workflows/.github/workflows/codeql.yml@v1
```

## dependency-review

**Ubicación:** `.github/workflows/dependency-review.yml` · **Permisos del llamador:** `contents: read`

- SCA de Pull Requests con `actions/dependency-review-action`: compara las dependencias de base y head y **bloquea** si el PR introduce vulnerabilidades de severidad `>= fail-on-severity`.
- Solo actúa en eventos `pull_request` (en otros eventos el job se omite). Requiere el dependency graph habilitado (automático en repos públicos).

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `fail-on-severity` | string | no | `high` | Severidad mínima que bloquea (low, moderate, high, critical). |
| `fail-on-scopes` | string | no | `runtime` | Ámbitos de dependencias evaluados (runtime, development, unknown), separados por coma. |

```yaml
jobs:
  sca:
    permissions:
      contents: read
    uses: your-org/mbco-devsecops-challenge-workflows/.github/workflows/dependency-review.yml@v1
```

## aks-bootstrap

**Ubicación:** `.github/workflows/aks-bootstrap.yml` · **Permisos del llamador:** `contents: read`, `id-token: write`

Bootstrap idempotente posterior al aprovisionamiento de AKS:

1. `kubectl get nodes` y espera a que todos los nodos estén `Ready` (valida el acceso con OIDC + kubelogin).
2. `helm upgrade --install` de Ingress NGINX (versión de chart fijada) con la anotación de health probe de Azure Load Balancer.
3. Crea el namespace de la aplicación y aplica Pod Security Admission (`restricted` por defecto).
4. Verifica el rollout del controlador, la `IngressClass` y la IP pública del LoadBalancer.

La identidad necesita permisos de administración del clúster (p. ej. `Azure Kubernetes Service RBAC Cluster Admin`).

| Input | Tipo | Requerido | Default | Descripción |
|---|---|---|---|---|
| `aks-cluster-name` | string | sí | — | Nombre del clúster AKS. |
| `aks-resource-group` | string | sí | — | Resource group del clúster AKS. |
| `namespace` | string | sí | — | Namespace de la aplicación a crear. |
| `pod-security-level` | string | no | `restricted` | Nivel de Pod Security Admission aplicado (enforce) al namespace (privileged, baseline, restricted). |
| `ingress-nginx-chart-version` | string | no | `4.15.1` | Versión del chart ingress-nginx (https://kubernetes.github.io/ingress-nginx). |
| `ingress-namespace` | string | no | `ingress-nginx` | Namespace del controlador Ingress NGINX. |
| `helm-version` | string | no | `v4.3.2` | Versión de Helm. |
| `kubectl-version` | string | no | `v1.37.3` | Versión de kubectl. |
| `use-kubelogin` | boolean | no | `true` | Usa kubelogin (clústeres con Entra ID / Azure RBAC y cuentas locales deshabilitadas). |
| `timeout-seconds` | number | no | `600` | Timeout de cada verificación en segundos. |

| Secret | Requerido | Descripción |
|---|---|---|
| `AZURE_CLIENT_ID` | sí | Client ID de la identidad federada (requiere permisos de administración del clúster). |
| `AZURE_TENANT_ID` | sí | Tenant ID de Entra ID. |
| `AZURE_SUBSCRIPTION_ID` | sí | Suscripción del clúster. |

| Output | Descripción |
|---|---|
| `ingress-ip` | IP pública del Service LoadBalancer de Ingress NGINX. |

```yaml
jobs:
  bootstrap:
    permissions:
      contents: read
      id-token: write
    uses: your-org/mbco-devsecops-challenge-workflows/.github/workflows/aks-bootstrap.yml@v1
    with:
      aks-cluster-name: aks-example
      aks-resource-group: rg-example
      namespace: app-ns
    secrets:
      AZURE_CLIENT_ID: ${{ secrets.AZURE_CLIENT_ID }}
      AZURE_TENANT_ID: ${{ secrets.AZURE_TENANT_ID }}
      AZURE_SUBSCRIPTION_ID: ${{ secrets.AZURE_SUBSCRIPTION_ID }}
```

## Compatibilidad de versiones

| Contrato | Desde | Notas |
|---|---|---|
| Todos los listados | `v1.0.0` (no publicado aún) | Primer contrato estable. Los nombres anteriores (`project-path`, `registry-password`, `AZURE_CLIENT_SECRET`, `terraform-backend-*`) nunca fueron funcionales y no se mantienen. Ver [CHANGELOG](../CHANGELOG.md). |

Quitar o renombrar un input, secret u output, o volver requerido uno opcional, es un **breaking change** (versión mayor). Ver [versioning.md](versioning.md).
