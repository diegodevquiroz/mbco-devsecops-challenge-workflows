# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) · versionado [SemVer](https://semver.org/lang/es/). Los consumidores fijan el tag mayor `v1`. Cada release publica `vX.Y.Z` y mueve `v1`.

## [Unreleased]

### Added
- `aks-bootstrap`: input `ingress-dns-label` (anotación `azure-dns-label-name` en el Service de Ingress NGINX) y output `ingress-fqdn`, con validación de DNS y del puerto 80.
- `aks-bootstrap`: input opcional `argocd-chart-version` que instala Argo CD (sin Dex ni Notifications), más `argocd-public` (UI en `/argocd` del Ingress) y `argocd-allowed-cidrs` (lista de IPs permitidas).
- `aks-connect`: input `kubelogin-version` (fijado a `v0.2.22`), para no resolver `latest` con la API de GitHub.

### Fixed
- `terraform-apply`: el exit code 2 de `terraform plan -detailed-exitcode` (plan con cambios) ya no corta el step.

## [1.0.0] - sin publicar

Primera versión publicable. No hubo tags anteriores, así que no se mantiene compatibilidad con los nombres previos.

### Added
- Reusable workflows por etapa:
  - `ci`: build/tests, CodeQL, Dependency Review, secretos con Trivy y Checkov, en paralelo.
  - `release`: build, Trivy, SBOM, push a ACR y `release-metadata`.
  - `helm-deploy`.
  - `terraform-apply`: validate, plan, apply y destroy con aprobación.
  - `aks-bootstrap`.
- Composite actions `maven-build`, `checkov-scan`, `docker-build-push`, `aks-connect` y `setup-terraform`.
- `workflows-template/` con callers listos para copiar: `ci`, `build-scan-push`, `deploy-aks` y `terraform-apply`.
- Plan de Terraform guardado en el storage del state (contenedor `tfplan`) en lugar de un artefacto público. Se borra tras el apply.

### Changed
- Los IDs de Azure pasan como inputs desde GitHub Variables, no como secrets. La autenticación es solo OIDC, y cada etapa usa una identidad distinta.
- La documentación se consolidó en `README.md`; se eliminó `docs/reference.md`.

### Removed
- Workflows atómicos `java-build`, `codeql`, `dependency-review`, `iac-scan`, `docker-build-push` y `terraform`. Su lógica pasó a `ci`, `release`, `terraform-apply` y a las actions.
- Binarios `examples/` versionados por error.
