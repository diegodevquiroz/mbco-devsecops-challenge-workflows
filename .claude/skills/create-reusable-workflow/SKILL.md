---
name: create-reusable-workflow
description: Guía para crear o ampliar un reusable workflow (workflow_call) de la plataforma DevSecOps con contrato tipado, permisos mínimos, validación, documentación y ejemplo de consumo. Usar cuando se pida un nuevo workflow reutilizable o un cambio de contrato.
---
# Crear un reusable workflow

Sigue los pasos en orden y no avances si un paso falla.

1. **Analizar workflows similares.** Lista `.github/workflows/` y lee solo los 1–2 más parecidos. Decide: ¿input nuevo en uno existente, nuevo atómico o nuevo orquestador? Prefiere ampliar.
2. **Definir el contrato.** Propósito en una frase, capa (atómico u orquestador), side effects (publica, despliega o aplica) y si es un breaking change (`docs/versioning.md`).
3. **Diseñar inputs.** Nombres canónicos de `docs/standards.md` (`working-directory`, `severity`, `fail-on-findings`, `environment`, `*-version`…), cada uno con `type`, `description`, `required` y un `default` seguro (versiones exactas, controles activados).
4. **Definir secrets.** Solo los necesarios, explícitos, con `description`. Azure = `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` (OIDC). Nunca secretos como input.
5. **Definir permisos.** `permissions: {}` arriba y mínimos por job (`contents: read`; `id-token: write` solo si usa Azure).
6. **Implementar.** Cabecera con propósito y enlace a docs, `timeout-minutes`, primer step de validación de inputs, valores por `env:`, acciones de terceros por SHA (`git ls-remote https://github.com/<o>/<r> 'refs/tags/<tag>^{}'`, verificando sus inputs en el `action.yml` de ese SHA), `checkout` con `persist-credentials: false`, reportes con `if: always()` antes del gate, diagnósticos con `if: failure()`. Sin `./actions/*` (ADR-003). Si es un orquestador: `uses: ./.github/workflows/<x>.yml` y secretos uno a uno.
7. **Validar.** `./scripts/validate.sh` sin FAIL. Informa lo que quedó en SKIP.
8. **Documentar.** Sección en `docs/reusable-workflows.md` (ubicación, permisos del llamador, tabla de inputs/secrets/outputs, dependencias, restricciones), fila en el catálogo, README si es un orquestador, entrada en `CHANGELOG.md`.
9. **Crear un ejemplo de consumo.** Añádelo en `examples/<caso>/.github/workflows/` o amplía uno existente, con `your-org` y `@v1`. Vuelve a ejecutar `./scripts/validate.sh` (verifica el ejemplo contra el contrato).

Salida: lista de archivos tocados, resumen del contrato y resultado de la validación.
