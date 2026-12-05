# Ejemplo: consumidor Java/Maven

Servicio HTTP mínimo (`GET /`, `GET /health`) con tests JUnit, JaCoCo y un Dockerfile con usuario no root. Su pipeline ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) consume la plataforma en lugar de definir la lógica.

| Evento | Workflow de la plataforma | Qué demuestra |
|---|---|---|
| Pull request | `pull-request.yml` | Build, tests y security scanning (SCA + secretos) sin credenciales. |
| Push a `main` | `build-scan-push.yml` | Docker build, escaneo de la imagen, SBOM y **push a ACR solo si `ACR_LOGIN_SERVER` está configurado**. |
| Tras el push | `release-notes` (job local) | **Uso de outputs:** `project-version`, `image` e `image-ref-digest`. |
| Tras el push (opcional) | `deploy-validate.yml` | Despliegue por digest en `hello-dev` si `AKS_CLUSTER_NAME` está definido. |

## Usarlo como repositorio real

1. Copie el contenido de este directorio a la raíz de un repositorio nuevo.
2. Reemplace `your-org` en `ci.yml` por el owner del repositorio central y fije la versión.
3. Configure OIDC ([docs/azure-oidc.md](../../docs/azure-oidc.md)): una federated credential con subject `repo:<OWNER>/<REPO>:ref:refs/heads/main` y el rol `AcrPush` sobre el ACR (más los roles de AKS si despliega). El job de PR no usa Azure.
4. Secrets: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`. Variables: `ACR_LOGIN_SERVER` y, para desplegar, `AKS_CLUSTER_NAME` y `AKS_RESOURCE_GROUP`.

## Probar en local

```bash
mvn -B -ntp verify                   # tests + target/site/jacoco
docker build -t hello-service:local .
docker run --rm -p 8080:8080 hello-service:local
curl -s localhost:8080/health
```
