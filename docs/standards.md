# Estándares de desarrollo de la plataforma

Normas para **contribuir** a este repositorio. Se verifican con `./scripts/validate.sh`, salvo donde se indica.

## Naming

| Elemento | Convención | Ejemplo |
|---|---|---|
| Archivo de workflow / directorio de action | `kebab-case`, verbo-objeto o capacidad | `deploy-aks.yml`, `actions/trivy-scan` |
| `name:` del workflow | Title Case legible | `Deploy to AKS` |
| Job IDs / step IDs | `kebab-case` | `build`, `security-scan`, `id: meta` |
| Inputs / outputs | `kebab-case` | `working-directory`, `image-ref-digest` |
| Secrets | `UPPER_SNAKE_CASE` | `AZURE_CLIENT_ID` |
| Variables de entorno en scripts | `UPPER_SNAKE_CASE` | `NAMESPACE` |

Nombres canónicos que hay que reutilizar: `working-directory`, `severity`, `fail-on-findings`, `ignore-unfixed`, `artifact-prefix`, `environment`, `timeout-seconds`, `*-version`.

## Estructura

- Reusable workflows: `.github/workflows/*.yml`, planos. Los atómicos hacen una sola capacidad y los orquestadores solo componen.
- Composite actions: `actions/<nombre>/action.yml`.
- Plantillas: `workflow-templates/<nombre>.yml` + `.properties.json`.
- Workflows ejecutables del repo central: se registran en `EXECUTABLE_WORKFLOWS` de `scripts/validate-structure.sh`.
- Cabecera de cada workflow: un comentario con el propósito y el enlace a su sección en `docs/`.

## Inputs y outputs

- Todo input lleva `description`, `type` (en workflows) y `required`. Los opcionales llevan `default`.
- Los defaults son seguros y deterministas: versiones exactas, controles activados, sin publicar ni aplicar salvo que sea el propósito explícito del workflow.
- Prefiera `boolean`/`number` tipados en `workflow_call`. En las composite actions, documente `'true' | 'false'`.
- Valide en el primer step los valores con formato (nombres DNS, tags, enumeraciones) y falle con `::error::` explicando el valor esperado.
- Los outputs se exponen siempre con `description` y deben referenciar jobs o steps existentes (lo verifica `check-contracts.py`).

## Secrets

- Declárelos en `on.workflow_call.secrets` con `description` y `required`. Nunca como input.
- Prohibido: `secrets: inherit`, secrets en `run:` interpolados y `GITHUB_TOKEN` como secret declarado.

## Permisos

- `permissions: {}` a nivel superior en los reusable workflows y permisos mínimos por job.
- Documente en `docs/reusable-workflows.md` los permisos que el llamador debe conceder.
- Añadir un permiso a un workflow existente es un **breaking change**.

## Scripts (`run:`)

- `shell: bash` y `set -euo pipefail` en los scripts de más de una línea.
- Los inputs, outputs de steps y contextos `github.event.*` llegan **solo por `env:`** (prevención de inyección de scripts).
- Use arrays de bash para construir argumentos (`args+=(...)`) y cite siempre las variables.
- Escriba los outputs con `echo "k=v" >> "$GITHUB_OUTPUT"` y los resúmenes en `$GITHUB_STEP_SUMMARY`.

## Logs y manejo de errores

- Errores con `::error::<qué falló y cómo corregirlo>` y avisos con `::warning::`.
- No imprima secretos, tokens, kubeconfigs ni planes completos en el log. El plan se trunca en el resumen.
- Steps de diagnóstico con `if: ${{ failure() }}` y reportes con `if: ${{ always() }}`, siempre **antes** del gate.
- Cada job lleva `timeout-minutes`.

## Idempotencia

- Repetir un workflow con los mismos inputs no debe producir efectos distintos: `kubectl apply`, `create namespace --dry-run=client | apply`, `terraform apply` del plan guardado y tags de imagen derivados del commit.
- `concurrency` sin cancelación en las operaciones con estado (apply). En validaciones, el consumidor puede cancelar las ejecuciones en curso.

## Reutilización y compatibilidad

- Antes de crear un workflow o una action, compruebe si basta un input nuevo en uno existente.
- Los reusable workflows no dependen de `./actions/*` (ADR-003) y las composite actions no usan `uses: ./…`.
- Siga SemVer ([versioning.md](versioning.md)). Los cambios de contrato se reflejan en `docs/` y en `CHANGELOG.md` en el mismo PR.

## Testing

- Obligatorio: `./scripts/validate.sh` en verde. En CI se ejecuta con `--strict` (actionlint obligatorio).
- Recomendado: probar los cambios desde un repositorio consumidor de prueba apuntando a la rama (`@<rama>`) antes del merge. Esto no se puede automatizar sin infraestructura Azure de pruebas (ver el Roadmap).

## Seguridad

- Acciones de terceros fijadas por SHA de 40 caracteres con comentario `# vX.Y.Z` (verificado).
- `actions/checkout` con `persist-credentials: false`.
- Sin `pull_request_target` ni `write-all` (verificado).
- Imágenes de contenedor de los ejemplos: `USER` numérico no root. Se recomienda fijar las imágenes base por digest.
