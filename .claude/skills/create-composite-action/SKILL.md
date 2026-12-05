---
name: create-composite-action
description: Guía para crear una composite action (actions/<nombre>/action.yml) reutilizable, segura y documentada en la plataforma DevSecOps. Usar cuando se pida encapsular steps reutilizables para jobs a medida.
---
# Crear una composite action

1. **Identificar la funcionalidad reutilizable.** Confirma que son *steps* para jobs a medida (no un job completo, que sería un reusable workflow) y que no existe ya en `actions/`. Recuerda que los reusable workflows no consumen composite actions (ADR-003).
2. **Diseñar inputs y outputs.** Strings con `description`; booleanos `'true'|'false'`; defaults seguros y versiones exactas; outputs con `description` hacia steps con `id`. Los secretos llegan como input desde `${{ secrets.X }}` del llamador.
3. **Implementar `action.yml`.** `runs.using: composite`; cada `run` con `shell: bash` y `set -euo pipefail`; inputs solo por `env:`; arrays de bash para los argumentos; acciones de terceros por SHA verificado; **sin `uses: ./...`**; errores con `::error::`.
4. **Validar.** `./scripts/validate.sh` sin FAIL (estructura, contratos, `shell` y pinning).
5. **Documentar.** Sección `## actions/<nombre>` en `docs/composite-actions.md` con tabla de inputs/outputs, permisos, dependencias y ejemplo; fila en el catálogo; README; `CHANGELOG.md`.
6. **Crear un ejemplo.** Un uso mínimo en la sección de docs y, si aporta, en `examples/`. Vuelve a validar.

Salida: archivos tocados, contrato y resultado de la validación.
