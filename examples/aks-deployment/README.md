# Ejemplo: despliegue en AKS

Un pipeline manual ([`.github/workflows/deploy.yml`](.github/workflows/deploy.yml)) que despliega una imagen **por digest** con `deploy-validate.yml` usando manifiestos propios ([`k8s/`](k8s/)).

| Aspecto | Cómo se demuestra |
|---|---|
| Autenticación Azure | OIDC con `azure/login` (sin secretos de larga duración). |
| Configuración de kubectl | `azure/setup-kubectl` + `azure/aks-set-context` (`use-kubelogin` si el clúster usa Entra ID). |
| Despliegue | `kubectl apply -f k8s/` en `hello-<env>` + `kubectl set image` con el digest. |
| Validación | `rollout status` y réplicas listas frente a las deseadas. |
| Health checks | Probes de readiness/liveness en el manifiesto + verificación `/health` por `kubectl port-forward`. |
| Manejo de errores | Diagnóstico automático (describe/events/logs), `rollout undo` y el job `report`, que falla con un mensaje claro. |

Los manifiestos aplican `runAsNonRoot` con UID 10001, root filesystem de solo lectura, `capabilities: drop ALL` y `seccomp RuntimeDefault`. Son compatibles con la imagen de [`examples/java-maven`](../java-maven/).

## Prerrequisitos

1. OIDC ([docs/azure-oidc.md](../../docs/azure-oidc.md)): una federated credential por environment (`repo:<OWNER>/<REPO>:environment:dev`, `qa` y `production`), o `ref:refs/heads/<rama>` si los environments no están disponibles en su plan.
2. Roles: *Azure Kubernetes Service Cluster User Role* sobre el clúster y RBAC en los namespaces `hello-*`. El kubelet necesita `AcrPull` sobre el ACR.
3. Variables `AKS_CLUSTER_NAME` y `AKS_RESOURCE_GROUP`, y los secrets `AZURE_CLIENT_ID`, `AZURE_TENANT_ID` y `AZURE_SUBSCRIPTION_ID`.
4. Environments `dev`, `qa` y `production`, con *required reviewers* en `production` si su plan lo permite (ver [docs/security.md](../../docs/security.md#compatibilidad-con-github-free)).

## Ejecutar

*Actions → Deploy → Run workflow*, eligiendo el entorno y la imagen (`<ACR_NAME>.azurecr.io/hello-service@sha256:...`).

## Validar los manifiestos

```bash
# Requiere acceso al clúster (valida contra el API server, sin aplicar cambios)
kubectl apply --dry-run=server -n hello-dev -f k8s/
```

`./scripts/validate.sh` del repositorio central solo comprueba que el YAML se puede parsear.
