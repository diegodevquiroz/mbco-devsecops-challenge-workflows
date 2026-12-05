# Referencia de contratos

Inputs, secrets y outputs de cada reusable workflow y composite action. `scripts/check-contracts.py` verifica que este documento esté al día.

## Reusable workflows

### java-build

`.github/workflows/java-build.yml` · **Permisos del llamador:** `contents: read`

Build y tests Maven (Java 21, Maven exacto verificado por SHA-512). Artefactos `java-test-results` (Surefire + JaCoCo) y `java-package` (JAR).

| Input | Tipo | Req. | Default | Descripción |
|---|---|---|---|---|
| `java-version` | string | no | `21` | Versión de Java (Temurin). |
| `maven-version` | string | no | `''` | Versión exacta de Maven (X.Y.Z), verificada por SHA-512. Vacío = Maven del runner. |
| `working-directory` | string | no | `.` | Directorio que contiene el pom.xml. |
| `upload-package` | boolean | no | `false` | Publica target/*.jar como artefacto java-package. |

### codeql

`.github/workflows/codeql.yml` · **Permisos del llamador:** `contents: read`, `security-events: write`

SAST con CodeQL (`build-mode: none`). Publica en Code Scanning y **bloquea** alertas con `security-severity >= fail-on-severity`.

| Input | Tipo | Req. | Default | Descripción |
|---|---|---|---|---|
| `language` | string | no | `java-kotlin` | Lenguaje de CodeQL (java-kotlin, python, javascript-typescript, ...). Se analiza con build-mode none. |
| `queries` | string | no | `security-extended` | Suite de consultas (security-extended, security-and-quality). |
| `fail-on-severity` | string | no | `7.0` | Bloquea alertas con security-severity >= umbral (9.0 critical, 7.0 high, 4.0 medium). |

### dependency-review

`.github/workflows/dependency-review.yml` · **Permisos del llamador:** `contents: read`

SCA de PR con Dependency Review: **bloquea** dependencias nuevas vulnerables de severidad `>= fail-on-severity`. Solo en `pull_request`.

| Input | Tipo | Req. | Default | Descripción |
|---|---|---|---|---|
| `fail-on-severity` | string | no | `high` | Severidad mínima que bloquea (low, moderate, high, critical). |

### iac-scan

`.github/workflows/iac-scan.yml` · **Permisos del llamador:** `contents: read`

Checkov sobre `directory` y, si se indica, sobre el chart Helm **renderizado**. Cualquier check fallido bloquea. Artefacto `iac-reports`.

| Input | Tipo | Req. | Default | Descripción |
|---|---|---|---|---|
| `directory` | string | no | `.` | Directorio a escanear. |
| `framework` | string | no | `''` | Frameworks de Checkov separados por coma (terraform, dockerfile, ...). Vacío = autodetección. |
| `helm-chart` | string | no | `''` | Chart Helm a renderizar (helm template) y escanear con el framework kubernetes. Vacío = omitir. |
| `helm-values-file` | string | no | `''` | Archivo de valores para renderizar el chart (p. ej. ci/scan-values.yaml). |
| `skip-checks` | string | no | `''` | IDs de checks a omitir, separados por coma (justificar en el consumidor). |
| `checkov-version` | string | no | `3.4.14` | Versión de Checkov (PyPI). |

### docker-build-push

`.github/workflows/docker-build-push.yml` · **Permisos del llamador:** `contents: read`, `id-token: write`

Build local → Trivy (vulnerabilidades con fix + secretos) + SBOM → **gate** → push a ACR por OIDC. Devuelve el digest y publica el artefacto `image-metadata` (`{image, tag, commit}`).

| Input | Tipo | Req. | Default | Descripción |
|---|---|---|---|---|
| `registry` | string | sí | — | Login server del ACR (ej. myacr.azurecr.io). |
| `image-name` | string | sí | — | Repositorio de la imagen en el registry, sin tag (ej. team/app). |
| `image-tag` | string | no | `''` | Tag de la imagen. Vacío = SHA completo del commit. |
| `working-directory` | string | no | `.` | Contexto de build de Docker. |
| `dockerfile` | string | no | `Dockerfile` | Dockerfile relativo a working-directory. |
| `severity` | string | no | `CRITICAL,HIGH` | Severidades de Trivy que bloquean la publicación. |
| `trivy-version` | string | no | `v0.76.2` | Versión de Trivy. |

| Secret | Descripción |
|---|---|
| `AZURE_CLIENT_ID` | Client ID de la identidad federada con AcrPush. |
| `AZURE_TENANT_ID` | Tenant ID de Entra ID. |
| `AZURE_SUBSCRIPTION_ID` | Suscripción que contiene el ACR. |

| Output | Descripción |
|---|---|
| `image` | Referencia inmutable publicada (registry/name@sha256:...). Úsela para desplegar. |
| `digest` | Digest sha256 de la imagen publicada. |

### terraform

`.github/workflows/terraform.yml` · **Permisos del llamador:** `contents: read`, `id-token: write`

fmt/validate + plan (artefacto de 1 día y resumen) y, con `apply: true`, apply del **mismo** plan en el `environment` indicado, solo si hay cambios.

| Input | Tipo | Req. | Default | Descripción |
|---|---|---|---|---|
| `working-directory` | string | sí | — | Directorio raíz del módulo Terraform. |
| `backend-config` | string | no | `''` | Configuración parcial del backend, una entrada key=value por línea. |
| `var-file` | string | no | `''` | Archivo .tfvars relativo a working-directory. Vacío = ninguno. |
| `apply` | boolean | no | `false` | Aplica el plan si contiene cambios. |
| `environment` | string | no | `''` | GitHub Environment del apply (aprobación obligatoria si apply=true). |
| `terraform-version` | string | no | `1.17.2` | Versión exacta de Terraform. |

| Secret | Descripción |
|---|---|
| `AZURE_CLIENT_ID` | Client ID de la identidad federada. |
| `AZURE_TENANT_ID` | Tenant ID de Entra ID. |
| `AZURE_SUBSCRIPTION_ID` | Suscripción de destino. |

| Output | Descripción |
|---|---|
| `has-changes` | 'true' si el plan contiene cambios. |

### aks-bootstrap

`.github/workflows/aks-bootstrap.yml` · **Permisos del llamador:** `contents: read`, `id-token: write`

Idempotente: `kubectl get nodes`, Ingress NGINX con Helm, namespace con Pod Security `restricted` y verificación de la IP pública.

| Input | Tipo | Req. | Default | Descripción |
|---|---|---|---|---|
| `aks-cluster-name` | string | sí | — | Nombre del clúster AKS. |
| `aks-resource-group` | string | sí | — | Resource group del clúster AKS. |
| `namespace` | string | sí | — | Namespace de la aplicación a crear. |
| `ingress-nginx-chart-version` | string | no | `4.15.1` | Versión del chart ingress-nginx. |
| `timeout-seconds` | number | no | `600` | Timeout de cada verificación en segundos. |

| Secret | Descripción |
|---|---|
| `AZURE_CLIENT_ID` | Client ID de la identidad federada (requiere AKS RBAC Cluster Admin). |
| `AZURE_TENANT_ID` | Tenant ID de Entra ID. |
| `AZURE_SUBSCRIPTION_ID` | Suscripción del clúster. |

| Output | Descripción |
|---|---|
| `ingress-ip` | IP pública del LoadBalancer de Ingress NGINX. |

### helm-deploy

`.github/workflows/helm-deploy.yml` · **Permisos del llamador:** `contents: read`, `id-token: write`

En el `environment` indicado: `helm upgrade --install` por digest y validación E2E (rollout, pods Ready, endpoints, HPA, Ingress, HTTP 200 + contenido). Artefacto `deployment-evidence`.

| Input | Tipo | Req. | Default | Descripción |
|---|---|---|---|---|
| `aks-cluster-name` | string | sí | — | Nombre del clúster AKS. |
| `aks-resource-group` | string | sí | — | Resource group del clúster AKS. |
| `namespace` | string | sí | — | Namespace destino (debe existir; lo crea aks-bootstrap). |
| `chart-path` | string | sí | — | Ruta del chart en el repo consumidor. |
| `release-name` | string | sí | — | Nombre del release (y de sus recursos). |
| `image` | string | sí | — | Imagen por digest (registry/name@sha256:...). Se rechazan tags. |
| `ref` | string | no | `''` | Commit del repo consumidor cuyo chart se despliega. Vacío = github.sha. |
| `environment` | string | sí | — | GitHub Environment del despliegue (required reviewers). |
| `ingress-path` | string | no | `/` | Ruta solicitada a través del Ingress en la validación E2E. |
| `expected-content` | string | no | `''` | Texto que debe contener la respuesta HTTP 200 vía Ingress. Vacío = solo se valida el código. |
| `timeout-seconds` | number | no | `300` | Timeout del rollout y de cada validación. |

| Secret | Descripción |
|---|---|
| `AZURE_CLIENT_ID` | Client ID de la identidad federada (AKS RBAC Writer en el namespace). |
| `AZURE_TENANT_ID` | Tenant ID de Entra ID. |
| `AZURE_SUBSCRIPTION_ID` | Suscripción del clúster. |

| Output | Descripción |
|---|---|
| `endpoint` | URL pública validada. |

## Composite actions

Las usan los reusable workflows por referencia completa (`<owner>/mbco-devsecops-challenge-workflows/actions/<x>@main`): en un workflow reutilizable, `./` apuntaría al repo consumidor.

### aks-connect

`actions/aks-connect/action.yml` · **Usada por:** `aks-bootstrap`, `helm-deploy`

Autentica en Azure por OIDC, instala kubectl, kubelogin y Helm, y configura el contexto de un AKS con Entra ID + Azure RBAC.

| Input | Req. | Default | Descripción |
|---|---|---|---|
| `client-id` | sí | — | Client ID de la identidad federada (pasar desde un secret). |
| `tenant-id` | sí | — | Tenant ID de Entra ID (pasar desde un secret). |
| `subscription-id` | sí | — | Suscripción del clúster (pasar desde un secret). |
| `cluster-name` | sí | — | Nombre del clúster AKS. |
| `resource-group` | sí | — | Resource group del clúster AKS. |
| `kubectl-version` | no | `v1.37.3` | Versión de kubectl. |
| `helm-version` | no | `v4.3.2` | Versión de Helm. |

### setup-terraform

`actions/setup-terraform/action.yml` · **Usada por:** `terraform` y el job de validación de PR del repo infra

Instala una versión exacta de Terraform y, opcionalmente, ejecuta fmt -check y validate (sin backend).

| Input | Req. | Default | Descripción |
|---|---|---|---|
| `terraform-version` | no | `1.17.2` | Versión exacta de Terraform. |
| `working-directory` | no | `.` | Directorio del módulo Terraform para las validaciones. |
| `validate` | no | `true` | Ejecuta terraform fmt -check, init -backend=false y validate ('true' | 'false'). |
