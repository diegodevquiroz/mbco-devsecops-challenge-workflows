# Ejemplo: consumidor Terraform en Azure

Un módulo mínimo (un resource group) con backend remoto `azurerm` y un pipeline ([`.github/workflows/infra.yml`](.github/workflows/infra.yml)) que consume `infra.yml` de la plataforma.

| Paso | Dónde | Cuándo |
|---|---|---|
| Checkov (IaC) | `security-scan.yml` | Siempre, antes del plan |
| `terraform fmt -check`, `init`, `validate` | `terraform-plan.yml` | Siempre |
| `terraform plan` (publica `tfplan`) | `terraform-plan.yml` | Siempre |
| `terraform apply tfplan` | `terraform-apply.yml` | Push a `main` o `workflow_dispatch` con `apply=true`, **solo si hay cambios** |

## Controles de aprobación

- **Con environments** (repo público, o privado con un plan que los incluya): cree el environment `production` con *required reviewers*. El apply espera la aprobación.
- **GitHub Free con repo privado:** los environments no están disponibles y `environment` se ignora. Alternativa: quite `push` de la condición de `apply` y aplique solo con `workflow_dispatch` (`apply=true`), lanzado por mantenedores después de revisar el plan del PR. Ver [docs/security.md](../../docs/security.md#compatibilidad-con-github-free).

## Prerrequisitos

1. Una cuenta de almacenamiento con un contenedor `tfstate`. La identidad necesita `Storage Blob Data Contributor` sobre el contenedor.
2. OIDC ([docs/azure-oidc.md](../../docs/azure-oidc.md)): federated credentials para `pull_request` (plan), `environment:production` (apply) y, si usa `workflow_dispatch` sin environment, `ref:refs/heads/main`. Para el plan basta `Reader`; para el apply, `Contributor` en el scope del RG. Mejor con identidades separadas.
3. Variables `TFSTATE_RESOURCE_GROUP` y `TFSTATE_STORAGE_ACCOUNT`, y los secrets `AZURE_CLIENT_ID`, `AZURE_TENANT_ID` y `AZURE_SUBSCRIPTION_ID`.

## Probar en local (sin credenciales)

```bash
cd infra
terraform fmt -check -recursive
terraform init -backend=false && terraform validate
```
