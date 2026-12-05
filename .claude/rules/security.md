---
paths:
  - ".github/**"
  - "actions/**"
  - "workflow-templates/**"
  - "examples/**"
  - "docs/security.md"
  - "docs/azure-oidc.md"
---
# Seguridad

- Mínimo privilegio: `permissions: {}` + permisos por job. `id-token: write` solo donde se habla con Azure. Nunca `write-all`.
- Azure solo por OIDC (`client-id`, `tenant-id`, `subscription-id`). Nunca `creds`, client secrets ni credenciales de larga duración.
- Secretos explícitos; prohibido `secrets: inherit`. Nunca imprimir secretos, tokens, kubeconfigs ni planes completos.
- Inyección: `${{ inputs.* }}`, `${{ secrets.* }}`, `${{ github.event.* }}` y `github.head_ref` nunca dentro de `run:`; pasarlos por `env:`.
- Supply chain: acciones de terceros `@<sha de 40> # vX.Y.Z` verificados con `git ls-remote`; herramientas con versión exacta; nada de `curl | sh` desde ramas.
- `actions/checkout` con `persist-credentials: false`. Sin `pull_request_target`.
- Gates antes de publicar o desplegar; reportes como artefactos con `if: always()`.
- Excepciones (`severity`, `checkov-skip-checks`, `fail-on-findings: false`) solo visibles y justificadas en el YAML del consumidor.
- Placeholders (`your-org`, `<...>`) en lugar de identificadores reales.
