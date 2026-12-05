# Contribuir

## Flujo

1. Cree una rama desde `main` (`feat/…`, `fix/…`, `docs/…`, `chore/…`).
2. Haga el cambio siguiendo [docs/standards.md](docs/standards.md).
3. Si cambia un contrato (input, secret, output o permiso), actualice en el **mismo PR**:
   - `docs/reusable-workflows.md` o `docs/composite-actions.md`
   - Los ejemplos y plantillas afectados
   - `CHANGELOG.md` (`## [Unreleased]`), indicando si es breaking ([docs/versioning.md](docs/versioning.md))
4. Ejecute `./scripts/validate.sh` y adjunte el resumen al PR.
5. Abra el PR. `platform-ci.yml` debe estar en verde y hace falta la revisión de un mantenedor.

## Checklist del PR

- [ ] `./scripts/validate.sh` sin FAIL (indique qué checks quedaron en SKIP).
- [ ] Acciones de terceros nuevas o actualizadas fijadas por SHA con `# vX.Y.Z`.
- [ ] Sin `${{ inputs.* }}`, `${{ secrets.* }}` ni `${{ github.event.* }}` interpolados en `run:`.
- [ ] Permisos mínimos; si se añade un permiso, está marcado como breaking.
- [ ] Documentación y CHANGELOG actualizados.
- [ ] Probado desde un consumidor apuntando a la rama (`@<rama>`), cuando aplica.

## Crear componentes

Si usa Claude Code, las skills `create-reusable-workflow` y `create-composite-action` guían el proceso. Si no, siga los mismos pasos que describen esas skills en `.claude/skills/`.

## Actualizar pins de acciones

```bash
git ls-remote https://github.com/<owner>/<action> 'refs/tags/vX.Y.Z^{}' 'refs/tags/vX.Y.Z'
```

Use el SHA del commit (la línea `^{}` si el tag es anotado), revise el changelog de la acción y verifique que los inputs que usamos siguen existiendo en su `action.yml`.
