# Versionamiento

> Estado actual: **no hay releases publicadas** y el repositorio todavía no está bajo control de versiones con un remoto. La primera release prevista es `v1.0.0` (ver [CHANGELOG](../CHANGELOG.md)).

## Semantic Versioning

Cada release es un tag `vMAJOR.MINOR.PATCH` sobre `main` y versiona **todo el repositorio** a la vez (workflows, actions y plantillas).

| Cambio | Versión | Ejemplos |
|---|---|---|
| **MAJOR** (breaking) | `v2.0.0` | Quitar o renombrar un input/secret/output. Volver requerido un input opcional. Cambiar un default de forma que altere el comportamiento (p. ej. `fail-on-findings` o `push`). Exigir un permiso nuevo al llamador. |
| **MINOR** | `v1.1.0` | Un input opcional nuevo con default compatible. Un output, workflow o action nuevos. |
| **PATCH** | `v1.0.1` | Corrección de un bug sin cambiar el contrato. Actualización de los SHAs de acciones de terceros o de las versiones por defecto de herramientas sin efecto en el contrato. |

Endurecer la política de seguridad por defecto (por ejemplo, una severidad bloqueante más) se considera **MAJOR**, porque puede romper pipelines que hoy pasan. Las correcciones urgentes de seguridad pueden publicarse como MINOR, siempre anunciadas en el CHANGELOG.

## Tags y alias de versión mayor

- `vX.Y.Z`: inmutable. Nunca se mueve ni se borra.
- `vX`: alias **móvil** que apunta a la última `vX.Y.Z`. Es el que se recomienda a los consumidores.

```bash
git tag -a v1.2.0 -m "v1.2.0" && git push origin v1.2.0
git tag -fa v1 -m "v1 -> v1.2.0" v1.2.0 && git push origin v1 --force
```

Mover `v1` requiere permisos de escritura y debe hacerlo un mantenedor. Proteja los tags `v*` con rulesets cuando el plan lo permita.

## Cómo referenciar la plataforma

| Referencia | Estabilidad | Recomendado para |
|---|---|---|
| `@v1` | Recibe minors y patches automáticamente | La mayoría de consumidores |
| `@v1.2.0` | Fijo, pero un tag puede moverse si alguien con permisos lo fuerza | Entornos que quieren controlar las actualizaciones |
| `@<sha de 40 caracteres>` | **Inmutable** | Entornos regulados o de máxima garantía de supply chain. Combínelo con Dependabot para actualizarlo. |
| `@main` | Inestable | Solo para probar la plataforma. Nunca en producción. |

Con referencias por SHA, los orquestadores llaman a los atómicos del **mismo commit**, así que todo el pipeline queda fijado.

## Política de ramas

- `main`: siempre liberable. Los cambios entran por PR con `platform-ci.yml` en verde y revisión.
- Ramas de trabajo: `feat/…`, `fix/…`, `docs/…`, `chore/…`.
- Una versión mayor anterior que necesite parches se mantiene en `release/vN`.

## Breaking changes y deprecaciones

1. Marque el elemento como deprecado en una MINOR: añada `[DEPRECATED]` a la `description` del input, emita `::warning::` cuando se use y regístrelo en el CHANGELOG con la alternativa.
2. Mantenga la compatibilidad durante **al menos una versión minor** y anuncie la fecha de retirada.
3. Retírelo en la siguiente MAJOR y documente la migración en el CHANGELOG.
4. La major anterior recibe solo parches de seguridad durante el periodo acordado (por defecto, 3 meses).

## Changelog

`CHANGELOG.md` sigue el formato *Keep a Changelog*. Cada PR añade su entrada en `## [Unreleased]`, y al publicar se renombra a la versión con la fecha.
