# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) · versionado [SemVer](https://semver.org/lang/es/).

## [Unreleased] → v1.0.0

Primera versión publicable. Las anteriores no se publicaron como tag, así que no se mantiene compatibilidad con sus nombres.

### Added
- Reusable workflows atómicos: `java-build`, `codeql`, `dependency-review`, `iac-scan`, `docker-build-push`, `terraform`, `aks-bootstrap` y `helm-deploy`.
- Composite actions `aks-connect` y `setup-terraform`, consumidas por los workflows.
- Gates bloqueantes:
  - CodeQL por `security-severity`.
  - Dependency Review.
  - Checkov, que también escanea el chart Helm renderizado.
  - Trivy antes del push a ACR.
- Validación E2E vía Ingress, con evidencias guardadas como artefacto.

### Changed
- Se simplificó la plataforma. Los consumidores componen las etapas directamente, sin orquestadores intermedios:
  - `security-scan` pasó a ser `iac-scan`, solo con Checkov. El SCA y los secretos los cubren Dependency Review y GitHub Secret Scanning.
  - `terraform-plan`, `terraform-apply` e `infra` se unificaron en `terraform`.
  - `deploy-aks`, `validate-deployment` y `deploy-validate` se unificaron en `helm-deploy`, que solo despliega con Helm y por digest.
  - `kubectl-setup` pasó a ser `aks-connect`.
- `docker-build-push` solo usa OIDC, siempre publica el SBOM y genera el artefacto `image-metadata`.

### Removed
- Orquestadores `pull-request`, `build-scan-push`, `deploy-validate` e `infra`.
- Composite actions sin uso: `checkov-scan`, `docker-build-push`, `setup-java` y `trivy-scan`.
- `examples/` y `workflow-templates/`. Los consumidores reales sirven de ejemplo.
- Documentación duplicada: se consolidó en `README.md` y `docs/reference.md`.
- `scripts/validate-structure.sh` y la configuración `.claude/` (reglas, skills y agentes), que quedó integrada en `CLAUDE.md`.
