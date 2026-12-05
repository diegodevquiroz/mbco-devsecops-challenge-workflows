# Onboarding de un repositorio consumidor

> `your-org` y los valores `<...>` son placeholders.

## 1. Requisitos

- Repositorio en GitHub con Actions habilitado.
- Para aplicaciones: un proyecto Maven con `pom.xml` y un `Dockerfile`. Para IaC: un módulo Terraform con un backend `azurerm`.
- Una suscripción de Azure con ACR, AKS y/o una cuenta de almacenamiento para el estado de Terraform, según el caso.

## 2. Acceso al repositorio central

- **Central público:** no hace falta configurar nada.
- **Central privado:** en el repositorio central, *Settings → Actions → General → Access*, permita el acceso a repositorios del mismo owner. Sin esto, el consumidor verá un error de workflow no encontrado (ver [troubleshooting](troubleshooting.md#reusable-workflow-no-encontrado)).
- **Organización con allow-list de acciones:** permita `your-org/mbco-devsecops-challenge-workflows/*` y las acciones de terceros que usa la plataforma (ver [architecture.md](architecture.md#dependencias-externas)).

## 3. Permisos

Declare siempre `permissions` en cada job que llama a la plataforma:

| Workflow | Permisos del job llamador |
|---|---|
| `pull-request`, `java-build`, `security-scan` | `contents: read` |
| `build-scan-push`, `docker-build-push`, `deploy-*`, `validate-deployment`, `infra`, `terraform-*` | `contents: read`, `id-token: write` |

## 4. Secrets y variables

| Nombre | Tipo | Necesario para |
|---|---|---|
| `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` | Secret | Todo lo que toca Azure |
| `ACR_LOGIN_SERVER` | Variable | Imágenes |
| `REGISTRY_USERNAME`, `REGISTRY_PASSWORD` | Secret | Solo con `auth-method: credentials` |

## 5. OIDC

Cree la identidad, sus federated credentials (una por contexto: PR, rama, environment) y los roles mínimos siguiendo [azure-oidc.md](azure-oidc.md).

## 6. Elegir workflows

| Necesidad | Workflow |
|---|---|
| Validar PRs de una app Java | `pull-request.yml` |
| CI completo + imagen en ACR | `build-scan-push.yml` |
| Desplegar en AKS | `deploy-validate.yml` (o `deploy-aks.yml` + `validate-deployment.yml`) |
| Infraestructura | `infra.yml` |
| Pasos sueltos en jobs propios | [Composite actions](composite-actions.md) |

Puede partir de las [plantillas](workflow-templates.md) o de los [ejemplos](../examples/).

## 7. Configurar inputs

Consulte la tabla de inputs de cada workflow en [reusable-workflows.md](reusable-workflows.md). Configuración mínima de una app:

```yaml
name: CI
on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
permissions: {}
jobs:
  pr:
    if: ${{ github.event_name == 'pull_request' }}
    permissions:
      contents: read
    uses: your-org/mbco-devsecops-challenge-workflows/.github/workflows/pull-request.yml@v1
  release:
    if: ${{ github.event_name == 'push' }}
    permissions:
      contents: read
      id-token: write
    uses: your-org/mbco-devsecops-challenge-workflows/.github/workflows/build-scan-push.yml@v1
    with:
      image-name: <IMAGE_NAME>
      registry-url: ${{ vars.ACR_LOGIN_SERVER }}
    secrets:
      AZURE_CLIENT_ID: ${{ secrets.AZURE_CLIENT_ID }}
      AZURE_TENANT_ID: ${{ secrets.AZURE_TENANT_ID }}
      AZURE_SUBSCRIPTION_ID: ${{ secrets.AZURE_SUBSCRIPTION_ID }}
```

Si su repo tiene `actionlint`, ejecútelo antes del primer push. Aunque no resuelve los workflows remotos, sí valida la sintaxis.

## 8. Ejecución

1. Abra un PR. Debe ejecutarse `pr` (build + seguridad) sin credenciales.
2. Haga merge. Debe ejecutarse `release`, que publica la imagen y expone `image-ref-digest`.
3. Para desplegar, encadene `deploy-validate.yml` con `image: ${{ needs.release.outputs.image-ref-digest }}`.

## 9. Validación

- Revise el resumen de cada job: resultado de los controles, versión, imagen publicada.
- Descargue los artefactos `*-reports` (Trivy/Checkov/SBOM) como evidencia.
- Compruebe en ACR que el tag `sha-<commit>` existe y que su digest coincide con `image-ref-digest`.

## 10. Troubleshooting

Ver [troubleshooting.md](troubleshooting.md).
