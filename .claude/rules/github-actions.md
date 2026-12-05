---
paths:
  - ".github/workflows/**"
  - "workflow-templates/**"
  - "examples/**/.github/workflows/**"
---
# GitHub Actions: convenciones

- YAML con 2 espacios y strings con comillas solo cuando hace falta (`'21'`, `'.'`). Expresiones en `if:` siempre con `${{ }}`.
- `name:` del workflow en Title Case y job/step IDs en kebab-case. Cada step con `name:`.
- Cabecera de comentario: propósito y enlace a `docs/reusable-workflows.md#<ancla>`.
- Triggers: los workflows de la plataforma son `workflow_call`. Solo `platform-ci.yml` usa `pull_request`/`push`. Nunca `pull_request_target`.
- `concurrency`: la definen los consumidores, salvo en operaciones con estado (`terraform-apply`: `cancel-in-progress: false`).
- Cada job con `runs-on: ubuntu-latest` y `timeout-minutes`.
- Outputs: `echo "k=v" >> "$GITHUB_OUTPUT"`; exponer en `jobs.<id>.outputs` y en `on.workflow_call.outputs`.
- Errores: `::error::` con instrucción de corrección; diagnósticos con `if: ${{ failure() }}`; reportes con `if: ${{ always() }}` antes del gate.
- Para jobs con needs que pueden omitirse, usar `if: ${{ !failure() && !cancelled() }}` (el `success()` implícito se propaga a través de los jobs omitidos).
- Reutilizar antes que duplicar: ¿basta con un input nuevo en un workflow existente?
- Validar con `./scripts/validate.sh`.
