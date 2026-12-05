# CLAUDE.md

Plataforma DevSecOps sobre GitHub Actions: reusable workflows en `.github/workflows/` (todos `workflow_call`, salvo `platform-ci.yml`) y composite actions en `actions/`. Los consumidores son `mbco-devsecops-challenge-app` y `mbco-devsecops-challenge-infra`, que referencian `@main`.

## Reglas

1. **Simple y referenciado:** no agregar workflows, actions, inputs ni docs que ningún consumidor use. Antes de crear algo nuevo, evaluar si basta con un input en un workflow existente.
2. **Contratos:** cada input lleva `description`, `type` y `required`, y los opcionales un `default` seguro. Los secretos se declaran en `secrets:` y nunca como input. Si cambia un contrato, actualizar en el mismo cambio `docs/reference.md`, `CHANGELOG.md` y los consumidores.
3. **Seguridad:**
   - `permissions: {}` arriba y permisos mínimos por job.
   - Azure solo por OIDC.
   - Actions de terceros fijadas con `@<sha40> # vX.Y.Z`, verificando el SHA con `git ls-remote`.
   - Valores dinámicos siempre por `env:`, nunca `${{ }}` dentro de `run:`.
   - `actions/checkout` con `persist-credentials: false`.
   - Nunca `secrets: inherit` ni `pull_request_target`.
4. **Composite actions dentro de workflows:** referenciarlas como `diegodevquiroz/mbco-devsecops-challenge-workflows/actions/<x>@main`. Con `./`, la ruta apunta al repo del consumidor.
5. **Jobs:** `runs-on: ubuntu-latest` y `timeout-minutes`. Los reportes se suben con `if: always()` antes del gate y los diagnósticos se ejecutan con `if: failure()`.
6. **Sin acciones externas no autorizadas:** no ejecutar `terraform apply`, despliegues ni pushes sin autorización explícita. No afirmar que una validación pasó si no se ejecutó.

## Validación

```bash
./scripts/validate.sh
```
