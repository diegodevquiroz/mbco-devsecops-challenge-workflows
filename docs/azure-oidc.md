# Integración GitHub Actions ↔ Azure (OIDC)

La plataforma se autentica en Azure **solo** con OpenID Connect (Workload Identity Federation): GitHub emite un token firmado por ejecución y Entra ID lo canjea si coincide con una *federated credential* configurada. No hay client secrets.

> Todos los valores entre `<...>` son placeholders. Nunca escriba identificadores reales en este repositorio.

## 1. Elegir la identidad

| Opción | Cuándo |
|---|---|
| **Managed identity asignada por el usuario** (recomendada) | Equipo con acceso a una suscripción. Se gestiona como un recurso Azure más (y se puede crear con Terraform). |
| **App registration + service principal** | Cuando la política corporativa exige apps de Entra ID o se necesita acceso multi-tenant. |

```bash
# Managed identity
az identity create --resource-group <RG_IDENTITIES> --name <IDENTITY_NAME>
CLIENT_ID=$(az identity show -g <RG_IDENTITIES> -n <IDENTITY_NAME> --query clientId -o tsv)
PRINCIPAL_ID=$(az identity show -g <RG_IDENTITIES> -n <IDENTITY_NAME> --query principalId -o tsv)
```

## 2. Federated credentials: subject y audience

- **Issuer:** `https://token.actions.githubusercontent.com`
- **Audience:** `api://AzureADTokenExchange` (el valor que usa `azure/login` por defecto)
- **Subject:** debe coincidir **exactamente** con el claim `sub` del token. Lo determina el **repositorio consumidor** (no esta plataforma) y el contexto del job:

| Contexto del job | `sub` |
|---|---|
| Job **con** `environment: production` | `repo:<OWNER>/<REPO>:environment:production` |
| Push a `main` sin environment | `repo:<OWNER>/<REPO>:ref:refs/heads/main` |
| Pull request | `repo:<OWNER>/<REPO>:pull_request` |
| Tag | `repo:<OWNER>/<REPO>:ref:refs/tags/<TAG>` |

```bash
az identity federated-credential create \
  --resource-group <RG_IDENTITIES> --identity-name <IDENTITY_NAME> \
  --name gh-<REPO>-production \
  --issuer https://token.actions.githubusercontent.com \
  --subject "repo:<OWNER>/<REPO>:environment:production" \
  --audiences api://AzureADTokenExchange
```

Cree **una credencial por contexto** que deba autenticarse. Si `infra.yml` planifica en PRs y aplica con `environment: production`, necesita `:pull_request` y `:environment:production`. Use identidades distintas (lectura frente a escritura) para separar el plan del apply.

> Si el job usa `environment`, el `sub` pasa a ser el del environment aunque se ejecute en `main`. Es la causa más frecuente de `AADSTS700213` (ver [troubleshooting.md](troubleshooting.md#error-oidc)).

## 3. Permisos Azure (RBAC mínimo)

| Workflow | Rol | Scope |
|---|---|---|
| `docker-build-push` | `AcrPush` | El ACR |
| `deploy-aks`, `validate-deployment` | `Azure Kubernetes Service Cluster User Role` | El clúster AKS |
| | Con Azure RBAC para Kubernetes: `Azure Kubernetes Service RBAC Writer` (deploy) / `Reader` (validate) | `<AKS_ID>/namespaces/<NS>` |
| | Sin Azure RBAC: `RoleBinding` de Kubernetes al principal | Namespace |
| `terraform-plan` | `Reader` + `Storage Blob Data Contributor` (para el lock del estado) | Suscripción o RG + contenedor tfstate |
| `terraform-apply` | `Contributor` (+ `Role Based Access Control Administrator` si el código crea role assignments, como `AcrPull` para AKS) + `Storage Blob Data Contributor` | Lo más acotado posible |

```bash
az role assignment create --assignee-object-id "$PRINCIPAL_ID" --assignee-principal-type ServicePrincipal \
  --role AcrPush --scope "$(az acr show -n <ACR_NAME> --query id -o tsv)"
```

## 4. Configuración en el repositorio consumidor

| Tipo | Nombre | Valor |
|---|---|---|
| Secret | `AZURE_CLIENT_ID` | `clientId` de la identidad |
| Secret | `AZURE_TENANT_ID` | Tenant de Entra ID |
| Secret | `AZURE_SUBSCRIPTION_ID` | Suscripción de destino |
| Variable | `ACR_LOGIN_SERVER` | `<ACR_NAME>.azurecr.io` |

Estos valores no son credenciales, pero se guardan como secrets para que se enmascaren en los logs y porque los contratos los reciben como `secrets`. Con environments (cuando el plan lo permite), defínalos **por environment** para que cada uno apunte a su propia identidad.

El job llamador concede `id-token: write`:

```yaml
jobs:
  image:
    permissions:
      contents: read
      id-token: write
    uses: your-org/mbco-devsecops-challenge-workflows/.github/workflows/docker-build-push.yml@v1
    with:
      image-name: hello-service
      registry-url: ${{ vars.ACR_LOGIN_SERVER }}
    secrets:
      AZURE_CLIENT_ID: ${{ secrets.AZURE_CLIENT_ID }}
      AZURE_TENANT_ID: ${{ secrets.AZURE_TENANT_ID }}
      AZURE_SUBSCRIPTION_ID: ${{ secrets.AZURE_SUBSCRIPTION_ID }}
```

## 5. Cómo se usa en cada workflow

- **Login:** `azure/login` con `client-id`, `tenant-id` y `subscription-id`, sin `creds` ni `client-secret`, lo que activa OIDC.
- **ACR:** `az acr login --name <acr>` con la sesión anterior (`docker-build-push`).
- **AKS:** `azure/aks-set-context` obtiene un kubeconfig de usuario. Si el clúster tiene Entra ID integrado y las cuentas locales deshabilitadas, use `use-kubelogin: true`.
- **Terraform:** sin `azure/login`. El provider `azurerm` y el backend leen `ARM_USE_OIDC=true`, `ARM_CLIENT_ID`, `ARM_TENANT_ID` y `ARM_SUBSCRIPTION_ID`. El backend necesita `use_oidc=true` y, para autenticarse con Entra ID en lugar de con la access key, `use_azuread_auth=true` (en `backend-config` o en el bloque `backend`).

## 6. Endurecimiento opcional

- Restrinja aún más el `sub` personalizando la plantilla de claims de OIDC del repositorio u organización (API de GitHub *OIDC subject claim customization*), por ejemplo incluyendo `job_workflow_ref` para aceptar solo tokens emitidos al ejecutar un workflow concreto de esta plataforma.
- Separe identidades por environment y por función (push, deploy, plan, apply).
