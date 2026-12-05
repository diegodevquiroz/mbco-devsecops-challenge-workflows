# Composite Actions

Bloques de *steps* reutilizables para equipos que construyen jobs propios. Para pipelines completos se recomiendan los [reusable workflows](reusable-workflows.md). Las tablas se obtuvieron de cada `action.yml`, y `scripts/check-contracts.py` verifica que estén documentadas.

## Reglas comunes

- **Ubicación:** `actions/<nombre>/action.yml`, con `runs.using: composite`.
- **Referencia:** `uses: your-org/mbco-devsecops-challenge-workflows/actions/<nombre>@<ref>` (`your-org` es un placeholder). Desde este mismo repositorio también vale `./actions/<nombre>` después de `actions/checkout`.
- **Inputs:** siempre son *strings*. Los booleanos se pasan como `'true'`/`'false'`.
- **Shell:** todos los steps `run` usan `shell: bash` con `set -euo pipefail`. Los inputs llegan a los scripts solo a través de `env:`, nunca interpolados.
- **Secretos:** una composite action **no puede leer `secrets.*`**. El llamador los pasa como input desde un secret (`${{ secrets.X }}`) y GitHub los enmascara en los logs.
- **Permisos:** una composite action hereda los permisos del job que la ejecuta. Cada sección indica el mínimo que necesita.
- **Versionamiento:** la misma estrategia de tags que el repositorio ([versioning.md](versioning.md)). Las acciones de terceros internas están fijadas por SHA.

| Acción | Propósito |
|---|---|
| [`actions/setup-java`](#actionssetup-java) | JDK + caché Maven + Maven exacto verificado. |
| [`actions/setup-terraform`](#actionssetup-terraform) | Terraform exacto + fmt/validate sin backend. |
| [`actions/trivy-scan`](#actionstrivy-scan) | Escaneo de filesystem o imagen con política. |
| [`actions/checkov-scan`](#actionscheckov-scan) | Escaneo IaC con política. |
| [`actions/docker-build-push`](#actionsdocker-build-push) | Build → escaneo → push con digest. |
| [`actions/kubectl-setup`](#actionskubectl-setup) | kubectl/kubelogin + contexto AKS. |

---

## actions/setup-java

Instala el JDK con `actions/setup-java` (caché `maven` opcional). Si se indica `maven-version`, descarga Maven de `archive.apache.org`, verifica su SHA-512 y lo antepone en el `PATH`.

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `java-version` | no | `21` | Versión de Java. |
| `java-distribution` | no | `temurin` | Distribución del JDK. |
| `maven-version` | no | `''` | Versión exacta de Maven (X.Y.Z). Vacío = Maven preinstalado del runner. |
| `cache-dependencies` | no | `true` | Habilita la caché de ~/.m2 ('true' \| 'false'). |

| Output | Descripción |
|---|---|
| `java-version` | Versión de Java instalada. |
| `maven-version` | Versión de Maven disponible en el PATH. |

**Dependencias:** `actions/setup-java`.

**Permisos:** ninguno adicional. **Variables de entorno:** usa `RUNNER_TEMP` y escribe en `GITHUB_PATH` y `GITHUB_OUTPUT`.

```yaml
- uses: actions/checkout@<sha> # v7
  with:
    persist-credentials: false
- id: java
  uses: your-org/mbco-devsecops-challenge-workflows/actions/setup-java@v1
  with:
    java-version: '21'
    maven-version: 3.9.9
- run: mvn -B -ntp verify
```

## actions/setup-terraform

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `terraform-version` | no | `1.17.2` | Versión exacta de Terraform. |
| `working-directory` | no | `.` | Directorio del módulo Terraform para las validaciones. |
| `validate` | no | `true` | Ejecuta terraform fmt -check, init -backend=false y validate ('true' \| 'false'). |

| Output | Descripción |
|---|---|
| `terraform-version` | Versión de Terraform instalada. |

**Dependencias:** `hashicorp/setup-terraform`.

**Permisos:** ninguno. `validate: 'true'` ejecuta `init -backend=false`, así que no necesita credenciales cloud y sirve para PRs.

```yaml
- uses: your-org/mbco-devsecops-challenge-workflows/actions/setup-terraform@v1
  with:
    working-directory: infra
```

## actions/trivy-scan

Instala Trivy con `aquasecurity/setup-trivy` (versión fijada, sin `curl | sh`), genera JSON, tabla y SARIF y cuenta vulnerabilidades y secretos. Con `fail-on-findings: 'true'` falla si encuentra hallazgos.

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `scan-type` | no | `fs` | Tipo de escaneo ('fs' \| 'image'). |
| `target` | sí | — | Ruta (fs) o referencia de imagen (image) a escanear. |
| `scanners` | no | `vuln,secret` | Scanners de Trivy separados por coma. |
| `severity` | no | `CRITICAL,HIGH` | Severidades reportadas y bloqueantes. |
| `ignore-unfixed` | no | `true` | Ignora vulnerabilidades sin fix ('true' \| 'false'). |
| `fail-on-findings` | no | `true` | Falla el step si hay hallazgos ('true' \| 'false'). |
| `report-dir` | no | `.trivy-reports` | Directorio de reportes (relativo al workspace). |
| `trivy-version` | no | `v0.76.2` | Versión de Trivy. |

| Output | Descripción |
|---|---|
| `findings-count` | Número de vulnerabilidades y secretos encontrados. |
| `report-json` | Ruta del reporte JSON. |
| `report-sarif` | Ruta del reporte SARIF. |

**Dependencias:** `aquasecurity/setup-trivy`.

**Permisos:** `contents: read`. Para escanear imágenes privadas, el job debe autenticarse antes en el registry.

```yaml
- id: trivy
  uses: your-org/mbco-devsecops-challenge-workflows/actions/trivy-scan@v1
  with:
    scan-type: fs
    target: .
- if: ${{ always() }}
  uses: actions/upload-artifact@<sha> # v7
  with:
    name: trivy
    path: .trivy-reports/
```

## actions/checkov-scan

Instala una versión fijada de Checkov con `pip` y genera la salida CLI más los reportes JSON y SARIF. Con `soft-fail: 'false'` falla si hay checks fallidos.

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `directory` | no | `.` | Directorio a escanear. |
| `framework` | no | `''` | Framework de Checkov (terraform, kubernetes, dockerfile, ...). Vacío = autodetección. |
| `skip-checks` | no | `''` | IDs de checks a omitir, separados por coma. Documente cada excepción. |
| `soft-fail` | no | `false` | No falla aunque haya checks fallidos ('true' \| 'false'). |
| `report-dir` | no | `.checkov-reports` | Directorio de reportes (relativo al workspace). |
| `checkov-version` | no | `3.4.14` | Versión de Checkov (PyPI). |
| `python-version` | no | `3.12` | Versión de Python usada para instalar Checkov. |

| Output | Descripción |
|---|---|
| `failed-count` | Número de checks fallidos. |
| `report-json` | Ruta del reporte JSON. |
| `report-sarif` | Ruta del reporte SARIF. |

**Dependencias:** `actions/setup-python`.

**Permisos:** `contents: read`. Las severidades de Checkov solo están disponibles con la plataforma comercial (API key), así que la política se basa en checks fallidos y `skip-checks` documentados.

```yaml
- uses: your-org/mbco-devsecops-challenge-workflows/actions/checkov-scan@v1
  with:
    directory: infra
    framework: terraform
```

## actions/docker-build-push

Equivale al reusable `docker-build-push.yml` para jobs propios: build local, escaneo con Trivy, login opcional, push y digest. No publica si el escaneo falla.

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `image` | sí | — | Repositorio completo sin tag (ej. myacr.azurecr.io/team/app). |
| `tag` | no | `''` | Tag de la imagen. Vacío = sha-<commit corto>. |
| `context` | no | `.` | Contexto de build. |
| `dockerfile` | no | `Dockerfile` | Ruta del Dockerfile (relativa al workspace). |
| `push` | no | `true` | Publica la imagen si pasa el escaneo ('true' \| 'false'). |
| `registry` | no | `''` | Registry para docker login. Vacío = asume login previo (p. ej. az acr login). |
| `registry-username` | no | `''` | Usuario del registry (pasar desde un secret). |
| `registry-password` | no | `''` | Password/token del registry (pasar desde un secret; nunca en texto plano). |
| `scan-image` | no | `true` | Escanea la imagen antes de publicarla ('true' \| 'false'). |
| `severity` | no | `CRITICAL,HIGH` | Severidades bloqueantes. |
| `ignore-unfixed` | no | `true` | Ignora vulnerabilidades sin fix ('true' \| 'false'). |
| `fail-on-findings` | no | `true` | Bloquea el push si hay hallazgos ('true' \| 'false'). |
| `trivy-version` | no | `v0.76.2` | Versión de Trivy. |

| Output | Descripción |
|---|---|
| `image-ref` | Referencia por tag (image:tag). |
| `image-digest` | Digest sha256 de la imagen publicada (vacío si push='false'). |
| `image-ref-digest` | Referencia inmutable image@sha256:... (vacío si push='false'). |

**Dependencias:** `docker/setup-buildx-action`, `docker/build-push-action`, `aquasecurity/setup-trivy`, `docker/login-action`.

**Permisos:** `contents: read`. Para ACR con OIDC, ejecute antes `azure/login` y `az acr login` (con `id-token: write` en el job) y deje `registry` vacío.

```yaml
- uses: azure/login@<sha> # v3
  with:
    client-id: ${{ secrets.AZURE_CLIENT_ID }}
    tenant-id: ${{ secrets.AZURE_TENANT_ID }}
    subscription-id: ${{ secrets.AZURE_SUBSCRIPTION_ID }}
- run: az acr login --name "${ACR_NAME}"
  env:
    ACR_NAME: ${{ vars.ACR_NAME }}
- id: image
  uses: your-org/mbco-devsecops-challenge-workflows/actions/docker-build-push@v1
  with:
    image: ${{ vars.ACR_LOGIN_SERVER }}/hello-service
- run: echo "Desplegar ${REF}"
  env:
    REF: ${{ steps.image.outputs.image-ref-digest }}
```

## actions/kubectl-setup

Instala `kubectl` (y `kubelogin` si se pide), configura el contexto AKS y verifica la conexión. **Requiere `azure/login` previo.**

| Input | Requerido | Default | Descripción |
|---|---|---|---|
| `aks-cluster-name` | sí | — | Nombre del clúster AKS. |
| `aks-resource-group` | sí | — | Resource group del clúster AKS. |
| `kubectl-version` | no | `v1.37.3` | Versión de kubectl. |
| `use-kubelogin` | no | `false` | Usa kubelogin para clústeres con Entra ID / Azure RBAC ('true' \| 'false'). |
| `admin` | no | `false` | Usa credenciales de administrador del clúster ('true' \| 'false'). Evitar salvo necesidad justificada. |
| `verify-connection` | no | `true` | Verifica la conexión con el API server ('true' \| 'false'). |

| Output | Descripción |
|---|---|
| `kubectl-path` | Ruta del binario kubectl instalado. |

**Dependencias:** `azure/setup-kubectl`, `azure/use-kubelogin`, `azure/aks-set-context`.

**Permisos:** `id-token: write` para el `azure/login` previo (OIDC). Evite `admin: 'true'` salvo necesidad justificada y documentada.

```yaml
- uses: azure/login@<sha> # v3
  with:
    client-id: ${{ secrets.AZURE_CLIENT_ID }}
    tenant-id: ${{ secrets.AZURE_TENANT_ID }}
    subscription-id: ${{ secrets.AZURE_SUBSCRIPTION_ID }}
- uses: your-org/mbco-devsecops-challenge-workflows/actions/kubectl-setup@v1
  with:
    aks-cluster-name: <AKS_CLUSTER_NAME>
    aks-resource-group: <AKS_RESOURCE_GROUP>
```

> En los ejemplos, `<sha>` representa el SHA completo de la acción de terceros. Los SHAs vigentes están en los `action.yml` de este repositorio.
