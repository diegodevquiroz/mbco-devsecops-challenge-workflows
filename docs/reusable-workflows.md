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
| [`security-scan.yml`](#security-scan) | Atómico | SCA + secretos (Trivy fs) e IaC (Checkov) con política por severidad. |
| [`docker-build-push.yml`](#docker-build-push) | Atómico | Build → escaneo → SBOM → gate → push a ACR. Devuelve el digest. |
| [`deploy-aks.yml`](#deploy-aks) | Atómico | Despliegue en AKS (manifiestos o Deployment generado) con rollback. |
| [`validate-deployment.yml`](#validate-deployment) | Atómico | Rollout, réplicas listas y health checks. |
| [`terraform-plan.yml`](#terraform-plan) | Atómico | fmt, init, validate y plan; publica el plan. |
| [`terraform-apply.yml`](#terraform-apply) | Atómico | Aplica el plan guardado de la misma ejecución. |
| [`pull-request.yml`](#pull-request) | Orquestador | Validación de PR: build + seguridad. |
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

| Secret | Requerido | Descripción |
|---|---|---|
| `AZURE_CLIENT_ID` | sí | Client ID de la identidad federada. |
| `AZURE_TENANT_ID` | sí | Tenant ID de Entra ID. |
| `AZURE_SUBSCRIPTION_ID` | sí | Suscripción del clúster. |

**Dependencias:** `azure/login`, `azure/setup-kubectl`, `azure/use-kubelogin` (opcional), `azure/aks-set-context`.
**Restricciones:** la identidad necesita un rol que le permita obtener credenciales del clúster (p. ej. *Azure Kubernetes Service Cluster User Role*) y permisos RBAC en el namespace. El modo generado no fija `runAsNonRoot`, porque las imágenes con `USER` no numérico fallan esa verificación; se recomienda un UID numérico (ver [standards.md](standards.md)).

## validate-deployment

**Ubicación:** `.github/workflows/validate-deployment.yml` · **Permisos del llamador:** `contents: read`, `id-token: write`

Ejecuta `kubectl rollout status`, compara las réplicas listas con las deseadas y hace health checks:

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

| Secret | Requerido | Descripción |
|---|---|---|
| `AZURE_CLIENT_ID` | sí | Client ID de la identidad federada. |
| `AZURE_TENANT_ID` | sí | Tenant ID de Entra ID. |
| `AZURE_SUBSCRIPTION_ID` | sí | Suscripción del clúster. |

| Output | Descripción |
|---|---|
| `ready-replicas` | Réplicas listas al finalizar la validación. |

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

**Ubicación:** `.github/workflows/pull-request.yml` · **Permisos del llamador:** `contents: read` · **Compone:** `java-build.yml`, `security-scan.yml`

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

| Secret | Requerido | Descripción |
|---|---|---|
| `AZURE_CLIENT_ID` | sí | Ver workflow atómico |
| `AZURE_TENANT_ID` | sí | Ver workflow atómico |
| `AZURE_SUBSCRIPTION_ID` | sí | Ver workflow atómico |

| Output | Descripción |
|---|---|
| `ready-replicas` | Réplicas listas tras la validación. |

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

## Compatibilidad de versiones

| Contrato | Desde | Notas |
|---|---|---|
| Todos los listados | `v1.0.0` (no publicado aún) | Primer contrato estable. Los nombres anteriores (`project-path`, `registry-password`, `AZURE_CLIENT_SECRET`, `terraform-backend-*`) nunca fueron funcionales y no se mantienen. Ver [CHANGELOG](../CHANGELOG.md). |

Quitar o renombrar un input, secret u output, o volver requerido uno opcional, es un **breaking change** (versión mayor). Ver [versioning.md](versioning.md).
