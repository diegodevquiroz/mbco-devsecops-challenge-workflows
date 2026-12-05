---
name: validate-devsecops-platform
description: Ejecuta la validación integral de la plataforma DevSecOps (estructura, YAML, JSON, actionlint, contratos, permisos, referencias, documentación) y genera un informe conciso. Usar antes de un PR o una release, o cuando se pida comprobar el estado de la plataforma.
---
# Validar la plataforma

1. **Estructura, YAML, JSON, actionlint, shellcheck y contratos:** ejecuta `./scripts/validate.sh` (añade `--strict` si se pide paridad con CI). Esto cubre los pasos 1–7 del checklist:
   - estructura (`validate-structure.sh`): directorios, archivos obligatorios, workflows planos, plantillas con propiedades, actions, archivos vacíos, referencias `./`;
   - YAML y JSON parseables; campos obligatorios de las plantillas;
   - actionlint (workflows, plantillas, ejemplos) y shellcheck (scripts) si están instalados;
   - `check-contracts.py`: llamadas frente a contratos, tipos, outputs, permisos, pinning por SHA, `secrets: inherit`, inyección en `run:`, `shell` en composites.
2. **Revisión manual dirigida** (solo de los archivos cambiados, `git diff --name-only` si hay git):
   - ¿cambio de contrato o de permisos → breaking? ¿CHANGELOG actualizado?
   - ¿los nuevos SHAs corresponden a los tags indicados en el comentario?
3. **Documentación:** el checker ya verifica que cada input/secret/output aparezca en `docs/` y que los enlaces relativos resuelvan. Revisa a mano que la prosa siga siendo cierta para lo que cambió.
4. **Informe** (máximo ~20 líneas):

```
Validación DevSecOps — <fecha>
PASS: …   FAIL: …   SKIP (no ejecutado): …
Hallazgos: <archivo:línea — problema — corrección>
No verificable localmente: <p. ej. ejecución real en GitHub/Azure>
```

No declares PASS de un check que quedó en SKIP. Si una herramienta falta, indica cómo instalarla (`brew install actionlint shellcheck`), sin instalarla tú.
