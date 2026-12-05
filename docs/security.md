# Seguridad

Este documento describe los controles que la plataforma implementa, las decisiones y sus excepciones. Las reglas operativas para quien modifica el repositorio están en [`.claude/rules/security.md`](../.claude/rules/security.md) y se verifican con `scripts/check-contracts.py`.

## Principios aplicados

| Principio | Implementación |
|---|---|
| Least privilege | `permissions: {}` a nivel superior y permisos mínimos por job. `id-token: write` solo en los jobs que hablan con Azure. |
| Secure by default | `fail-on-findings: true`, `apply: false`, `persist-credentials: false` y escaneo de imagen activado. |
| Shift left | SCA, secretos e IaC en el PR (`pull-request.yml`) antes del merge. |
| Defense in depth | Escaneo de dependencias en el repo y escaneo de la imagen final, Checkov antes del plan y aprobación con environments. |
| Separation of duties | La validación de PR no usa credenciales. Publicar, desplegar y aplicar son jobs distintos con environment propio. |
| Immutable references | Acciones de terceros fijadas por SHA. Despliegue por digest. Herramientas con versión exacta. |
| Fail securely | El gate se evalúa antes del push. Los reportes se suben aunque el job falle. Rollback ante un rollout fallido. |

## GITHUB_TOKEN

- Ningún workflow usa el `GITHUB_TOKEN` para escribir. Los contratos antiguos declaraban `GITHUB_TOKEN` como secret de `workflow_call`, pero es un nombre reservado y no funcionaba.
- `actions/checkout` siempre con `persist-credentials: false`, para que el token no quede en `.git/config` al alcance de pasos posteriores.
- El consumidor debe fijar `permissions` en el job llamador. Si se omiten, se aplican los permisos por defecto del repositorio u organización, que pueden ser de escritura.

## Secretos

- Solo se pasan de forma explícita (`secrets: { NAME: ${{ secrets.NAME }} }`). `secrets: inherit` está **prohibido**, porque entregaría todos los secretos del consumidor al workflow llamado.
- Nunca se reciben como `inputs` en los reusable workflows, porque los inputs no se enmascaran. Las composite actions solo pueden recibirlos como input, y deben llegar desde `${{ secrets.X }}`.
- Nunca se interpolan en `run:`. Se pasan por `env:`.
- Los únicos secretos de la plataforma son identificadores de Azure y, de forma opcional, credenciales de registry (`auth-method: credentials`). Se prefiere OIDC.

## OIDC y Azure Workload Identity Federation

Los workflows que acceden a Azure piden un token OIDC a GitHub (`id-token: write`) y lo intercambian por un token de Entra ID mediante una *federated credential*. No hay credenciales de larga duración. Configuración: [azure-oidc.md](azure-oidc.md).

## Controles de escaneo

| Tipo | Herramienta | Dónde | Política por defecto |
|---|---|---|---|
| SAST | — (no implementado) | — | Ver el Roadmap. CodeQL requiere un repo público o GitHub Code Security en privados. |
| SCA (dependencias) | Trivy `fs --scanners vuln` | `security-scan.yml`, `actions/trivy-scan` | Bloquea `CRITICAL,HIGH` con fix disponible. |
| Secret scanning (código) | Trivy `--scanners secret` | `security-scan.yml`, escaneo de imagen | Bloquea cualquier secreto con severidad `CRITICAL,HIGH`. |
| Container scanning | Trivy `image` | `docker-build-push.yml`, `actions/docker-build-push` | Bloquea el push con `CRITICAL,HIGH` con fix. |
| IaC | Checkov | `security-scan.yml` (`scan-iac`), `infra.yml`, `actions/checkov-scan` | Bloquea con cualquier check fallido. |
| SBOM | Trivy CycloneDX | `docker-build-push.yml` | Se publica como evidencia; no bloquea. |

### Política de vulnerabilidades y excepciones

La política no es universal: cada pipeline la ajusta con inputs **visibles en su YAML**, para que cualquier excepción quede revisada en el PR del consumidor.

- `severity`: qué severidades bloquean. Para relajar la política (por ejemplo, solo `CRITICAL` en un servicio legacy), el consumidor lo declara y justifica en el PR.
- `ignore-unfixed: true` (por defecto): una vulnerabilidad sin parche no es accionable y bloquearía indefinidamente. Ponga `false` para auditorías.
- `checkov-skip-checks`: omitir checks concretos (`CKV_AZURE_XXX`) con un comentario que explique el motivo.
- `fail-on-findings: false`: modo solo informe, para adopción gradual. **No** se recomienda en ramas que publican o despliegan.
- Supresiones finas: `.trivyignore` en el repo consumidor y anotaciones `#checkov:skip=ID:motivo` en el código IaC.

## Code Scanning y SARIF

Los reportes SARIF se publican como artefactos (`*-reports`). Para verlos en la pestaña *Security* (repos públicos, o privados con GitHub Code Security), añada en el consumidor un job con `security-events: write` que descargue el artefacto y ejecute `github/codeql-action/upload-sarif` (fijado por SHA). No se incluye en la plataforma para no exigir ese permiso a quien no puede usarlo (ADR-006).

## Supply chain

- **Pinning:** todas las acciones de terceros están fijadas por SHA de commit con un comentario de versión (`@<sha> # vX.Y.Z`). Las referencias a esta plataforma usan tags (`@v1`), y en entornos regulados se recomienda fijarlas también por SHA ([versioning.md](versioning.md)).
- **Binarios:** Trivy se instala con `aquasecurity/setup-trivy` en una versión fijada, Checkov con `pip install checkov==X` y Maven con verificación SHA-512 contra el `.sha512` publicado por Apache. Este control protege la integridad pero no la autenticidad; la verificación GPG queda en el Roadmap. Se eliminó el `curl … | sh` desde la rama `main`.
- **Imágenes:** despliegue por digest (`image-ref-digest`) y SBOM por imagen. Las attestations de provenance no están implementadas.
- **Código no confiable:** no se usa `pull_request_target`. `pull-request.yml` no necesita secretos, así que los PRs desde forks se ejecutan con el token de solo lectura.
- **Mantenimiento de los pins:** actualícelos con Dependabot (`package-ecosystem: github-actions`, disponible en todos los planes) en este repositorio.

## Gestión de artefactos y evidencias

| Artefacto | Contenido | Retención |
|---|---|---|
| `<prefix>-test-results`, `<prefix>-coverage` | Surefire y JaCoCo | 7 días (`artifact-retention-days`) |
| `security-reports`, `iac-reports` | Trivy y Checkov (JSON/SARIF) | 30 días |
| `image-reports` | Trivy de la imagen (JSON/SARIF) y SBOM CycloneDX | 30 días |
| `terraform-plan` | `tfplan` binario y lockfile. **Puede contener valores sensibles.** | 1 día |

Cualquiera con acceso de lectura al repositorio puede descargar los artefactos. El resumen de cada job (`$GITHUB_STEP_SUMMARY`) recoge el resultado de los controles como evidencia de la ejecución.

## Compatibilidad con GitHub Free

Las funciones dependen del plan y de la visibilidad del repositorio. Esta tabla resume la documentación de GitHub en el momento de escribirla; verifique los planes vigentes antes de decidir.

| Función | Repo público (todos los planes) | Repo privado en Free | Alternativa en Free privado |
|---|---|---|---|
| Environments y secrets de environment | Sí | No (requiere Pro/Team/Enterprise) | Deje `environment` vacío y controle el apply con `apply:` + `workflow_dispatch` manual. |
| Required reviewers en environments | Sí | No (en privados, requiere Enterprise) | Despliegue/apply solo con `workflow_dispatch` ejecutado por mantenedores. Revisión obligatoria del PR. |
| Protección de ramas / rulesets | Sí | No (requiere Pro/Team) | Convención de equipo + `platform-ci.yml` visible en cada PR. |
| Secret scanning / push protection | Sí | No (requiere Secret Protection) | Trivy `--scanners secret` (incluido en la plataforma). |
| Code scanning (CodeQL / SARIF) | Sí | No (requiere Code Security) | Reportes SARIF como artefacto (incluido). |
| Dependabot alerts / updates | Sí | Sí | — |
| Compartir reusable workflows desde un repo privado | — | Con repos del mismo owner, activando *Settings → Actions → General → Access* | Haga público el repositorio central si no contiene información sensible. |
| Workflow templates | Repo `.github` de una **organización** | Igual (cuenta personal: no soportado) | Copiar desde `workflow-templates/` o `examples/`. |
| Minutos de Actions | Ilimitados en runners estándar | Cuota mensual limitada | Use `paths:` y `concurrency` en los consumidores. |

`environment: ''` (valor por defecto) hace que el job se ejecute sin environment, de modo que los workflows funcionan en todos los planes.
