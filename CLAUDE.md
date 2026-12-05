# CLAUDE.md

Plataforma DevSecOps central sobre GitHub Actions. Otros repositorios consumen sus reusable workflows y composite actions por referencia versionada (`your-org/mbco-devsecops-challenge-workflows/...@v1`).

## Arquitectura (resumen)

- `.github/workflows/`: reusable workflows **planos** (sin subdirectorios). Orquestadores (`pull-request`, `build-scan-push`, `deploy-validate`, `infra`) que componen atómicos (`java-build`, `security-scan`, `docker-build-push`, `deploy-aks`, `validate-deployment`, `terraform-plan`, `terraform-apply`). `platform-ci.yml` es el único workflow ejecutable.
- `actions/<name>/action.yml`: composite actions para jobs a medida. Los reusable workflows **no** las usan (ADR-003).
- `workflow-templates/`: plantillas en el formato del repo `.github` de una organización (ADR-007).
- `examples/`: consumidores de referencia. `docs/`: documentación (fuente de verdad de los contratos).

## Reglas fundamentales

1. No inventar funcionalidades, inputs, versiones ni SHAs: verificar contra el código o el upstream.
2. Contratos (inputs/secrets/outputs/permisos) y `docs/` cambian en el mismo cambio; actualizar `CHANGELOG.md`.
3. Seguridad: mínimo privilegio, solo OIDC, acciones de terceros fijadas por SHA, valores por `env:` y nunca `${{ }}` en `run:`, sin `secrets: inherit`.
4. No ejecutar `terraform apply`/`destroy`, despliegues ni pushes sin autorización explícita.
5. No afirmar que una validación pasó si no se ejecutó.

## Validación

```bash
./scripts/validate.sh            # estructura, YAML, JSON, actionlint*, shellcheck*, contratos y docs
./scripts/validate.sh --strict   # como en CI (actionlint obligatorio)
python3 scripts/check-contracts.py
```

## Reglas especializadas (se cargan por ruta)

`.claude/rules/`: `github-actions.md`, `reusable-workflows.md`, `composite-actions.md`, `security.md`, `terraform.md`, `documentation.md`.
Skills: `create-reusable-workflow`, `create-composite-action`, `validate-devsecops-platform`. Subagentes: `workflow-reviewer`, `security-auditor`.
