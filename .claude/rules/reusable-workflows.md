---
paths:
  - ".github/workflows/**"
  - "docs/reusable-workflows.md"
---
# Reusable workflows

- Ubicación: `.github/workflows/<nombre>.yml`, sin subdirectorios. Registrar los ejecutables en `EXECUTABLE_WORKFLOWS` de `scripts/validate-structure.sh`.
- `on.workflow_call.inputs`: cada uno con `description`, `type` (`string|boolean|number`) y `required`; los opcionales con `default` seguro.
- Secrets explícitos en `on.workflow_call.secrets` con `description` y `required`. Nunca secretos como input. `GITHUB_TOKEN` no se declara (es reservado).
- Outputs: `value: ${{ jobs.<job>.outputs.<out> }}` con `description`.
- Permisos: `permissions: {}` a nivel superior y permisos mínimos por job. Documentar lo que el llamador debe conceder. Añadir un permiso es breaking.
- Composición: los orquestadores usan `uses: ./.github/workflows/<x>.yml` (mismo commit) y pasan los secretos uno a uno.
- No usar `./actions/*` dentro de reusable workflows: en otro repo, `./` es el workspace del consumidor (ADR-003).
- Consumo remoto: `your-org/mbco-devsecops-challenge-workflows/.github/workflows/<x>.yml@<ref>` a nivel de job.
- Compatibilidad: renombrar, quitar o volver requerido = MAJOR (`docs/versioning.md`).
- Tras cambiar un contrato: `docs/reusable-workflows.md` + ejemplos + plantillas + CHANGELOG. `check-contracts.py` detecta la deriva.
