---
paths:
  - "actions/**"
  - "docs/composite-actions.md"
---
# Composite actions

- `actions/<nombre>/action.yml` con `name`, `description` y `runs.using: composite`.
- Inputs: siempre strings; booleanos `'true' | 'false'` comparados como string (`inputs.x == 'true'`). Cada input con `description` y default cuando es opcional.
- Outputs: `value: ${{ steps.<id>.outputs.<k> }}` hacia un step con `id` existente.
- Cada step `run` con `shell: bash` y `set -euo pipefail` si tiene más de una línea.
- Inputs al script solo por `env:` (nunca `${{ inputs.* }}` en `run`). Argumentos con arrays de bash.
- No hay acceso a `secrets.*`: los secretos llegan como input desde `${{ secrets.X }}` del llamador.
- No usar `uses: ./...` (se resuelve contra el workspace del consumidor). Acciones de terceros fijadas por SHA.
- Fallar con `::error::` explicando el valor esperado. Sin efectos fuera de `RUNNER_TEMP`/workspace salvo `GITHUB_PATH`.
- Documentar en `docs/composite-actions.md` (inputs, outputs, permisos, ejemplo).
