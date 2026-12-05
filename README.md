# mbco-devsecops-challenge-workflows

Plataforma DevSecOps sobre GitHub Actions. Ofrece **reusable workflows** (`workflow_call`) y **composite actions** versionados, que los repositorios consumidores combinan para armar sus pipelines. Cada workflow aplica su propio gate de seguridad, se autentica en Azure solo por OIDC y fija sus dependencias a SHA.

## Consumidores

| Repositorio | Workflows de la plataforma que usa |
|---|---|
| [`mbco-devsecops-challenge-app`](https://github.com/diegodevquiroz/mbco-devsecops-challenge-app) | `java-build`, `codeql`, `dependency-review`, `iac-scan`, `docker-build-push`, `helm-deploy` |
| [`mbco-devsecops-challenge-infra`](https://github.com/diegodevquiroz/mbco-devsecops-challenge-infra) | `iac-scan`, `terraform`, `aks-bootstrap` y la action `setup-terraform` |

## Catálogo

| Workflow | Etapa | Gate (bloquea si…) |
|---|---|---|
| `java-build.yml` | Build + tests Maven | fallan la compilación o los tests |
| `codeql.yml` | SAST | hay alertas de CodeQL con `security-severity >= 7.0` |
| `dependency-review.yml` | SCA (PR) | el PR agrega dependencias con vulnerabilidades `high` o mayores |
| `iac-scan.yml` | IaC (Checkov) | hay algún check fallido (Terraform, Dockerfile o chart Helm renderizado) |
| `docker-build-push.yml` | Imagen → ACR | Trivy encuentra un CVE `CRITICAL`/`HIGH` con fix o un secreto. En ese caso **no se publica** |
| `terraform.yml` | Plan → aprobación → apply | el plan falla. El apply exige un environment con aprobación |
| `aks-bootstrap.yml` | Post-AKS | los nodos no están Ready, NGINX no queda operativo o no obtiene IP pública |
| `helm-deploy.yml` | Deploy + E2E | falla el rollout (con rollback automático), los pods, endpoints o HPA no están OK, o no hay HTTP 200 con el contenido esperado |

| Composite action | Uso |
|---|---|
| `actions/aks-connect` | Login OIDC + kubectl + kubelogin + Helm + contexto AKS (en `aks-bootstrap` y `helm-deploy`) |
| `actions/setup-terraform` | Instala Terraform y ejecuta fmt/validate (en `terraform` y en el PR del repo infra) |

Los inputs, secrets y outputs de cada uno están en [docs/reference.md](docs/reference.md).

## Uso

```yaml
jobs:
  sast:
    permissions:
      contents: read
      security-events: write
    uses: diegodevquiroz/mbco-devsecops-challenge-workflows/.github/workflows/codeql.yml@main

  image:
    permissions:
      contents: read
      id-token: write
    uses: diegodevquiroz/mbco-devsecops-challenge-workflows/.github/workflows/docker-build-push.yml@main
    with:
      registry: ${{ vars.ACR_LOGIN_SERVER }}
      image-name: my-service
    secrets:
      AZURE_CLIENT_ID: ${{ secrets.AZURE_CLIENT_ID }}
      AZURE_TENANT_ID: ${{ secrets.AZURE_TENANT_ID }}
      AZURE_SUBSCRIPTION_ID: ${{ secrets.AZURE_SUBSCRIPTION_ID }}
```

El llamador concede los permisos que indica la referencia y pasa los secretos uno por uno. `secrets: inherit` no se usa.

## Estándares

- **Mínimo privilegio:** `permissions: {}` a nivel de workflow y permisos explícitos en cada job. `id-token: write` solo en los jobs que hablan con Azure.
- **Azure solo por OIDC:** sin client secrets, credenciales de registry ni kubeconfig. AKS se usa con Entra ID + kubelogin.
- **Supply chain:** las actions de terceros se fijan a `@<sha de 40> # vX.Y.Z` y las herramientas (Trivy, Checkov, Terraform, Helm, kubectl) a una versión exacta.
- **Sin inyección:** los valores de `inputs`, `secrets` y `github.event` entran a los `run:` siempre por `env:`.
- **Imágenes inmutables:** se publica por SHA del commit y se despliega por digest. `helm-deploy` rechaza tags.
- **Gates con evidencia:** los reportes se suben como artefactos antes de aplicar el gate. No se usa `continue-on-error`.

## Versionado

SemVer con tags. Los consumidores usan el tag mayor móvil `@main` y lo mueven en cada release compatible:

```bash
git tag v1.0.0
git tag -f v1
git push origin v1.0.0
git push -f origin v1
```

Renombrar o quitar un input, volverlo obligatorio o pedir un permiso nuevo es un cambio **MAJOR**. Cada cambio se registra en [CHANGELOG.md](CHANGELOG.md).

## Validación

```bash
./scripts/validate.sh   # actionlint (+ shellcheck de los run:), shellcheck y scripts/check-contracts.py
```

Se ejecuta en `platform-ci.yml` en cada PR y push a `main`. El validador comprueba los pins, permisos e inyección, que los contratos de las actions se respeten, que cada action esté en uso y que todo esté documentado en `docs/reference.md`.
