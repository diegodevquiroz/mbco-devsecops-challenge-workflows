---
paths:
  - "**/*.md"
---
# Documentación

- Markdown con encabezados jerárquicos, tablas para contratos y bloques de código con lenguaje.
- Diagramas en Mermaid (`flowchart`, `sequenceDiagram`) solo cuando aclaran un flujo.
- Ejemplos funcionales: coherentes con los contratos reales (los verifica `check-contracts.py` en ejemplos y plantillas).
- Contratos en `docs/reusable-workflows.md` y `docs/composite-actions.md`: cada input/secret/output entre backticks; el checker falla si falta alguno.
- No inventar funcionalidades, badges, releases ni métricas. Lo pendiente va al Roadmap del README.
- Placeholders claros: `your-org`, `<ACR_NAME>`, etc.
- Enlaces relativos válidos (verificados). Actualizar los docs en el mismo cambio que el código; registrar en `CHANGELOG.md`.
- CLAUDE.md es un índice: no copiar documentación en él.
