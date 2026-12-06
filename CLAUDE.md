# CLAUDE.md

Plataforma DevSecOps sobre GitHub Actions:
- `.github/workflows/`: reusable workflows (`workflow_call`) más `platform-ci.yml`, que valida el repo.
- `actions/`: composite actions.
- `workflows-template/`: plantillas que los microservicios copian como callers. Son ejemplos sin lógica.

Los consumidores de referencia son `mbco-devsecops-challenge-app` (CI, release, promoción GitOps) y `mbco-devsecops-challenge-infra` (Terraform, manual). Todo se referencia por tag mayor: `@main`.

## Reglas

1. **Simple y referenciado:** no agregar workflows, actions, inputs ni docs que nadie use.
   - Toda action la usa un workflow.
   - Todo reusable lo usa una plantilla.
   - Toda la documentación vive en `README.md`.
2. **Sin lógica de microservicio:** los reusables no conocen nombres de apps, clústeres ni rutas. Todo llega por inputs. Las plantillas solo llevan valores marcados `# ajustar`.
3. **Contratos:**
   - Cada input lleva `description`, `type` y `required`; los opcionales llevan un `default` seguro.
   - Los IDs de Azure (client, tenant, subscription) son inputs que vienen de GitHub Variables. Azure se autentica solo por OIDC. El único secret es la clave de la GitHub App de `gitops-promote`, declarado y pasado explícitamente.
   - Si cambia un contrato, actualizar en el mismo cambio `README.md`, `CHANGELOG.md`, las plantillas y los consumidores.
4. **Seguridad:**
   - `permissions: {}` arriba y permisos mínimos por job.
   - Actions de terceros fijadas con `@<sha40> # vX.Y.Z`, verificando el SHA con `git ls-remote`.
   - Valores dinámicos siempre por `env:`, nunca `${{ }}` dentro de `run:`.
   - `actions/checkout` con `persist-credentials: false`.
   - Nunca `secrets: inherit`, `pull_request_target` ni `continue-on-error` en gates.
   - Nunca desplegar tags: solo digest.
   - Nunca desplegar aplicaciones desde Actions (`helm upgrade`, `kubectl apply`): lo hace Argo CD desde Git.
5. **Composite actions dentro de workflows:** referenciarlas como `diegodevquiroz/mbco-devsecops-challenge-workflows/actions/<x>@main`. Con `./`, la ruta apuntaría al repo del consumidor.
6. **Jobs:**
   - `runs-on: ubuntu-latest` y `timeout-minutes`.
   - Los reportes se suben con `if: always()` antes del gate.
   - Los diagnósticos se ejecutan con `if: failure()`.
7. **Sin acciones externas no autorizadas:**
   - No ejecutar `terraform apply`, despliegues, pushes ni tags sin autorización explícita.
   - No afirmar que una validación pasó si no se ejecutó.

## Validación

```bash
./scripts/validate.sh
```
