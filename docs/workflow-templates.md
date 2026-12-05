# Workflow Templates

## Qué son

Una *workflow template* es un YAML de partida que GitHub ofrece en **Actions → New workflow** de los repositorios de una organización, en la sección del nombre de la organización. Al elegirla, GitHub **copia** el archivo en el repositorio del usuario. A partir de ahí, ese archivo es del consumidor.

| | Workflow template | Reusable workflow |
|---|---|---|
| Mecanismo | Copia única | Referencia (`uses:`) en cada ejecución |
| Actualizaciones | No se propagan | Se propagan al mover el tag mayor (`v1`) |
| Contenido recomendado | Triggers, permisos y llamadas a reusable workflows | La lógica del pipeline |

Por eso las plantillas de esta plataforma son **finas**: solo declaran triggers, `permissions` y `uses:` hacia los orquestadores. La lógica sigue centralizada y versionada.

## Dónde deben vivir para que GitHub las muestre

1. Un repositorio llamado **`.github`** en la **organización**. Las cuentas personales no admiten plantillas.
2. Dentro, el directorio **`workflow-templates/`** en la raíz (no en `.github/workflow-templates/`).
3. Por cada plantilla, `<nombre>.yml` + `<nombre>.properties.json` (y, opcionalmente, un icono SVG).

Este repositorio guarda las plantillas en `workflow-templates/` con esa misma estructura para que se puedan sincronizar sin cambios (ADR-007). Mientras no exista el repo `.github` de la organización, cópielas a mano o use `examples/`.

> La visibilidad del repo `.github` y el plan de la organización determinan para qué repositorios se muestran las plantillas. Consulte la documentación vigente de GitHub.

## Plantillas disponibles

| Plantilla | Usa | Variables/secrets esperados |
|---|---|---|
| `java-maven-ci.yml` | `pull-request.yml` (PR) y `build-scan-push.yml` (push) | `vars.ACR_LOGIN_SERVER`, `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` |
| `terraform-infra.yml` | `infra.yml` (plan en PR y apply en push con environment `production`) | `vars.TFSTATE_RESOURCE_GROUP`, `vars.TFSTATE_STORAGE_ACCOUNT` y los 3 secrets de Azure |

Ambas usan el placeholder `your-org`, que hay que reemplazar, y `$default-branch`, que GitHub sustituye por la rama por defecto al copiarlas.

## `.properties.json`

```json
{
  "name": "Java Maven CI (DevSecOps)",
  "description": "Texto que aparece en la tarjeta de la plantilla.",
  "iconName": "octicon shield-check",
  "categories": ["Java", "Continuous integration"],
  "filePatterns": ["^pom\\.xml$"]
}
```

| Campo | Obligatorio | Notas |
|---|---|---|
| `name` | Sí | Título de la tarjeta. |
| `description` | Sí | Descripción corta. |
| `iconName` | No | `octicon <nombre>` o el nombre de un SVG del mismo directorio, sin extensión. |
| `categories` | No | Lenguajes (nombres de *linguist*, p. ej. `Java`, `HCL`) o categorías de workflow. Determinan dónde se recomienda. |
| `filePatterns` | No | **Expresiones regulares** sobre las rutas de la raíz del repositorio; si alguna coincide, GitHub sugiere la plantilla. |

`scripts/validate.sh` comprueba que cada `.yml` tenga su `.properties.json`, que el JSON sea válido y que existan `name`, `description` y `categories`. Las plantillas se analizan también con actionlint y con el verificador de contratos (inputs y secrets frente a los reusable workflows).

## Crear una plantilla nueva

1. Confirme que no la cubre ya una existente o un input nuevo de un orquestador.
2. Cree `workflow-templates/<nombre>.yml` con: triggers con `$default-branch`, `permissions: {}` a nivel superior, permisos mínimos por job y `uses:` hacia un reusable workflow `@v1` con secretos explícitos.
3. Cree `workflow-templates/<nombre>.properties.json`.
4. Ejecute `./scripts/validate.sh`.
5. Documéntela en la tabla de arriba y en `CHANGELOG.md`.

## Mantenimiento

- Cuando cambie la versión mayor de la plataforma, actualice el `@vN` de las plantillas en el mismo PR.
- Los consumidores que ya copiaron una plantilla no reciben los cambios, salvo los que vienen por el `@v1` de los reusable workflows. Anuncie los cambios relevantes en el CHANGELOG.
- La sincronización con el repo `.github` de la organización se hace a mano o mediante un PR. No se ha automatizado porque requeriría un token con escritura sobre otro repositorio.
