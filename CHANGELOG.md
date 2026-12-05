# Changelog

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado [SemVer](https://semver.org/lang/es/).

## [Unreleased]

Primera versión funcional de la plataforma; se publicará como `v1.0.0`. Las versiones previas del repositorio no eran ejecutables, así que **no se mantiene compatibilidad** con sus nombres.

### Changed (reestructuración)
- Reusable workflows movidos de `.github/workflows/reusable/` (GitHub no lo admite) a `.github/workflows/`.
- `pull-request.yml`, `build-scan-push.yml`, `deploy-validate.yml` e `infra.yml` convertidos en orquestadores `workflow_call` (antes llamaban workflows como steps, algo no válido).
- Contratos rediseñados: `project-path` → `working-directory`, `scan-container` → `scan-filesystem`, `image-name` de `deploy-aks` → `image`, `terraform-backend-*` → `backend-config`.
- Autenticación Azure solo por OIDC: eliminado `AZURE_CLIENT_SECRET`, que era requerido pero nunca se usaba. `azure-subscription-id` pasa de input a secret `AZURE_SUBSCRIPTION_ID`.
- `docker-build-push`: build local → escaneo → gate → push (antes escaneaba después de publicar). Eliminados los inputs `registry-username` y `registry-password` (secretos como inputs).
- `infra.yml`: `apply` opcional (`false` por defecto) y siempre del plan guardado (antes ejecutaba `apply -auto-approve` en cada push).
- Composite actions reescritas: inputs inexistentes o sin efecto, outputs no definidos, `secrets.*` en composites, `azure/setup-azure-cli` (no existe), `trivy-action@master` y `curl | sh` desde `main`.
- Plantillas: consumen los orquestadores en remoto, `filePatterns` como regex e `iconName` como octicon.

### Added
- `codeql.yml` (SAST con gate por `security-severity`), `dependency-review.yml` (SCA de PR) y `aks-bootstrap.yml` (kubectl get nodes, Ingress NGINX por Helm y namespace con Pod Security Admission).
- `pull-request.yml` compone CodeQL y Dependency Review; **el llamador debe conceder `security-events: write`**. Nuevos inputs `run-codeql`, `codeql-*`, `run-dependency-review`, `dependency-review-fail-on-severity`, `scan-filesystem`, `iac-framework`, `helm-chart`, `helm-values-file`.
- `security-scan.yml`: `iac-framework` y escaneo del chart Helm renderizado (`helm-chart`, `helm-values-file`).
- `deploy-aks.yml`/`deploy-validate.yml`: modo Helm (`chart-path`, `release-name`, `helm-values-file`, `helm-version`) que exige digest, y `ref` para desplegar el commit exacto.
- `validate-deployment.yml`: pods Ready, endpoints del Service, HPA, prueba HTTP vía Ingress (`expected-status`, `expected-content`) y artefacto de evidencias; output `endpoint`.
- `java-build.yml`: `upload-package` (artefacto del JAR). `build-scan-push.yml`: `run-security-scan`.
- Outputs: `project-version`, `image`, `image-digest`, `image-ref-digest`, `has-changes`, `trivy-findings`, `checkov-failed`, `ready-replicas`.
- SBOM CycloneDX, reportes JSON/SARIF como artefactos y resúmenes por job.
- Diagnóstico y rollback en `deploy-aks`, y health check por port-forward en `validate-deployment`.
- `platform-ci.yml`, `scripts/validate.sh`, `scripts/validate-structure.sh` y `scripts/check-contracts.py`.
- Documentación completa en `docs/`, ejemplos en `examples/` y configuración de Claude Code en `.claude/`.

### Security
- Todas las acciones de terceros fijadas por SHA. `persist-credentials: false`. `permissions: {}` por defecto. Inputs pasados por `env:`.

### Removed
- `workflows/` en la raíz: copia obsoleta de los workflows con rutas inválidas.
- Paso `github/super-linter` etiquetado como "Secret Scanning" (era un linter de Java); sustituido por Trivy `--scanners secret`.
