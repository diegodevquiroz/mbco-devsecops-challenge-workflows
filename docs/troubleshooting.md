# Troubleshooting

## Reusable workflow no encontrado

**Síntoma:** `error parsing called workflow ... workflow was not found` o `failed to fetch workflow`.

- La ruta debe ser `your-org/mbco-devsecops-challenge-workflows/.github/workflows/<archivo>.yml@<ref>`, **sin subdirectorios**. Las rutas antiguas `…/workflows/reusable/…` no existen.
- La ref (`v1`, tag o SHA) debe existir en el remoto.
- `uses:` de un reusable workflow va a nivel de **job**, no dentro de `steps`.

## Repositorio central sin acceso

**Síntoma:** el mismo error anterior, aunque la ruta sea correcta.

- Si el central es privado: *Settings → Actions → General → Access* debe permitir el acceso desde repositorios del owner. Desde un owner distinto no es posible, salvo que el central sea público.
- Revise la allow-list de acciones de la organización.

## Error de permisos

**Síntoma:** `The nested job '…' is requesting 'id-token: write', but is only allowed 'id-token: none'` o `Resource not accessible by integration`.

- Conceda en el job llamador los permisos de la tabla de [onboarding](onboarding.md#3-permisos). Un reusable workflow no puede tener más permisos que su llamador.
- Si no declara `permissions`, se aplican los permisos por defecto del repositorio, que pueden ser restrictivos.

## Error OIDC

**Síntoma:** `AADSTS700213: No matching federated identity record found for presented assertion subject 'repo:…'`, o `Unable to get ACTIONS_ID_TOKEN_REQUEST_URL`.

- `ACTIONS_ID_TOKEN_REQUEST_URL` ausente significa que falta `id-token: write`, o que es un PR desde un fork (no recibe token).
- `AADSTS700213` significa que el `sub` no coincide. El mensaje muestra el `sub` recibido; cree una federated credential exactamente con ese valor. Recuerde que un job con `environment` usa `…:environment:<nombre>` ([azure-oidc.md](azure-oidc.md#2-federated-credentials-subject-y-audience)).
- La audience debe ser `api://AzureADTokenExchange`.

## Error Azure Login

- `AADSTS7000215` o mensajes sobre el client secret: se está pasando `creds` o un secret. La plataforma solo usa OIDC.
- `No subscriptions found`: la identidad no tiene ningún rol en la suscripción de `AZURE_SUBSCRIPTION_ID`.
- Secrets vacíos: en `workflow_call` los secrets opcionales no definidos llegan vacíos. Revise los nombres en el repo o en el environment.

## Error ACR

- `unauthorized: authentication required` en el push: la identidad no tiene `AcrPush`, o el `registry-url` no corresponde al ACR (`<nombre>.azurecr.io`).
- `az acr login` falla con `DOCKER_COMMAND_ERROR`: el runner no es `ubuntu-latest` o Docker no está disponible.
- `image-name inválido`: debe ir en minúsculas y sin tag. `image-tag` debe seguir las reglas de los tags de Docker.

## Error AKS

- `Forbidden`: falta *Cluster User Role* o RBAC en el namespace ([azure-oidc.md](azure-oidc.md#3-permisos-azure-rbac-mínimo)).
- `kubelogin not found` o `exec: executable kubelogin not found`: el clúster usa Entra ID; ponga `use-kubelogin: true`.
- Timeout en el rollout: revise el diagnóstico automático (describe, events, logs). Las causas habituales son `ImagePullBackOff` (falta `AcrPull` del kubelet en el ACR), probes que fallan o falta de recursos.
- `container has runAsNonRoot and image has non-numeric user`: use un `USER` numérico en el Dockerfile.
- El health check por port-forward falla: compruebe `container-port` y que la ruta empiece por `/`.

## Error Terraform

- `terraform fmt -check` falla: ejecute `terraform fmt -recursive` en local.
- `Error acquiring the state lock`: hay otra ejecución en curso. `concurrency` serializa los apply de un mismo directorio, pero no los locks de terceros.
- `Saved plan is stale`: el estado cambió entre el plan y el apply. Vuelva a ejecutar el workflow.
- `Error: Backend initialization required` o un apply sin estado previo: falta backend remoto o `backend-config`.
- `subscription ID could not be determined`: falta `AZURE_SUBSCRIPTION_ID`, o el provider lo exige como variable; páselo con `var-file` o con `subscription_id` opcional.
- Artefacto `terraform-plan` no encontrado: el plan y el apply deben ejecutarse en la misma ejecución, con el mismo `plan-artifact-name`.

## Error de escaneo

- El job falla en *Enforce vulnerability policy*: hay hallazgos. Descargue `*-reports`, corrija (actualice la dependencia o la imagen base) o documente la excepción ([security.md](security.md#política-de-vulnerabilidades-y-excepciones)).
- Trivy no descarga su base de datos (rate limit o red): reintente; la caché de `setup-trivy` reduce la frecuencia de descarga.
- Checkov falla con `No such file or directory`: `iac-directory` es relativo a la raíz del repositorio.

## Error de referencias de versiones

- `Unable to resolve action ... unable to find version`: el SHA o tag no existe. Si actualizó un pin, compruebe que el SHA pertenece al repositorio de la acción.
- Comportamiento distinto entre ejecuciones: el consumidor usa `@v1` y la plataforma publicó una minor nueva. Fije `@v1.x.y` o un SHA para congelarlo.
- `input not defined`: el consumidor pasa un input que no existe en esa versión (por ejemplo, nombres antiguos como `project-path` o `registry-password`). Revise el [CHANGELOG](../CHANGELOG.md).
