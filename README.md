# mbco-devsecops-challenge-workflows

Plataforma interna de automatización **DevSecOps** sobre GitHub Actions: reusable workflows, composite actions y plantillas que los repositorios de aplicación e infraestructura consumen por referencia versionada, sin copiar la lógica de sus pipelines.

> **Estado:** pre-release. Todavía no hay tags publicados (`v1.0.0` es la primera release prevista). `your-org` es un placeholder en toda la documentación: reemplácelo por el owner real del repositorio.

## Problema que resuelve

Cada equipo mantenía su propio YAML de CI/CD: lógica duplicada, controles de seguridad desiguales, credenciales de larga duración y pipelines que divergían con el tiempo. Esta plataforma centraliza la lógica y la seguridad. Cada consumidor declara solo sus parámetros.

## Objetivos

- **Un único lugar** para la lógica de build, escaneo, publicación, despliegue e IaC.
- **Seguridad por defecto:** mínimo privilegio, OIDC, controles bloqueantes y referencias inmutables.
- **Contratos estables y documentados**, versionados con SemVer.
- **Compatibilidad con GitHub Free**, con alternativas documentadas a las funciones de pago.

## Características

- Build y tests Java/Maven, con Maven exacto opcional verificado por SHA-512.
- SCA y detección de secretos (Trivy), escaneo IaC (Checkov) y escaneo de imagen con política por severidad.
- La imagen se publica en ACR **solo si pasa los controles**, con salida del digest inmutable y SBOM CycloneDX.
- Despliegue en AKS (manifiestos propios o Deployment endurecido generado), con diagnóstico y rollback automáticos.
- Validación post-despliegue: rollout, réplicas listas y health check por port-forward o URL pública.
- Terraform: fmt, validate, plan publicado y apply del plan guardado, opcional y con aprobación vía environment.
- Autenticación con Azure exclusivamente por OIDC (Workload Identity Federation).
- Validación automatizada de la propia plataforma: estructura, YAML, JSON, actionlint, contratos, seguridad y deriva de la documentación.

## Arquitectura

```mermaid
flowchart LR
  C["Repo consumidor"] -->|"uses: …@v1"| O["Orquestadores<br/>pull-request · build-scan-push<br/>deploy-validate · infra"]
  O --> A["Atómicos<br/>java-build · security-scan · codeql · dependency-review<br/>docker-build-push · deploy-aks · aks-bootstrap<br/>validate-deployment · terraform-plan/apply"]
  C -->|"uses: …/actions/x@v1"| CA["Composite actions"]
  A -->|OIDC| AZ[("Azure: ACR · AKS · tfstate")]
```

Detalle, flujos y decisiones (ADR): [docs/architecture.md](docs/architecture.md).

## Componentes

### Reusable workflows (`.github/workflows/`)

| Workflow | Tipo | Propósito |
|---|---|---|
| `pull-request.yml` | Orquestador | Validación de PR: build + CodeQL + Dependency Review + IaC, sin credenciales cloud. |
| `build-scan-push.yml` | Orquestador | Build → seguridad → imagen escaneada → push. Devuelve el digest. |
| `deploy-validate.yml` | Orquestador | Despliegue en AKS + validación. |
| `infra.yml` | Orquestador | Checkov → plan → apply opcional con aprobación. |
| `java-build.yml` | Atómico | Build y tests Maven. |
| `security-scan.yml` | Atómico | Trivy fs (SCA + secretos) y Checkov (incluido el chart Helm renderizado). |
| `codeql.yml` | Atómico | SAST con CodeQL y gate por severidad. |
| `dependency-review.yml` | Atómico | SCA de PR con Dependency Review. |
| `docker-build-push.yml` | Atómico | Build, escaneo, SBOM, gate y push a ACR. |
| `deploy-aks.yml` | Atómico | Despliegue en AKS (Helm por digest, manifiestos o generado) con rollback. |
| `aks-bootstrap.yml` | Atómico | `kubectl get nodes`, Ingress NGINX (Helm) y namespace con Pod Security. |
| `validate-deployment.yml` | Atómico | Rollout, pods, endpoints, HPA, curl vía Ingress y evidencias. |
| `terraform-plan.yml` | Atómico | fmt/init/validate/plan y publicación del plan. |
| `terraform-apply.yml` | Atómico | Apply del plan guardado. |

`platform-ci.yml` es el único workflow ejecutable de este repositorio y valida la plataforma. Contratos completos en [docs/reusable-workflows.md](docs/reusable-workflows.md).

### Composite actions (`actions/`)

`setup-java`, `setup-terraform`, `trivy-scan`, `checkov-scan`, `docker-build-push` y `kubectl-setup`. Ver [docs/composite-actions.md](docs/composite-actions.md).

### Workflow templates (`workflow-templates/`)

`java-maven-ci` y `terraform-infra`. Ver [docs/workflow-templates.md](docs/workflow-templates.md).

## Estructura del repositorio

```text
.github/workflows/      Reusable workflows (planos) + platform-ci.yml
actions/<name>/         Composite actions (action.yml)
workflow-templates/     Plantillas + .properties.json (formato del repo .github de una org)
docs/                   Documentación de la plataforma
examples/               Consumidores de ejemplo: java-maven, terraform-azure, aks-deployment
scripts/                validate.sh, validate-structure.sh, check-contracts.py
.claude/                Reglas, subagentes y skills para Claude Code
```

## Tecnologías

GitHub Actions · Java 21 / Maven · Docker Buildx · Trivy · Checkov · Terraform (`azurerm`) · Azure Container Registry · Azure Kubernetes Service · Microsoft Entra ID (OIDC).

## Requisitos

- **Consumidor:** GitHub Actions habilitado, acceso al repositorio central y, para Azure, una identidad con federated credentials ([docs/azure-oidc.md](docs/azure-oidc.md)).
- **Contribuidor:** `bash`, `python3` con PyYAML y `jq`. Recomendados: `actionlint` y `shellcheck`.

## Uso

### Reusable workflows

```yaml
jobs:
  release:
    permissions:
      contents: read
      id-token: write
    uses: your-org/mbco-devsecops-challenge-workflows/.github/workflows/build-scan-push.yml@v1
    with:
      image-name: hello-service
      registry-url: ${{ vars.ACR_LOGIN_SERVER }}
    secrets:
      AZURE_CLIENT_ID: ${{ secrets.AZURE_CLIENT_ID }}
      AZURE_TENANT_ID: ${{ secrets.AZURE_TENANT_ID }}
      AZURE_SUBSCRIPTION_ID: ${{ secrets.AZURE_SUBSCRIPTION_ID }}
```

### Composite actions

```yaml
steps:
  - uses: actions/checkout@<sha> # v7
    with:
      persist-credentials: false
  - uses: your-org/mbco-devsecops-challenge-workflows/actions/trivy-scan@v1
    with:
      target: .
```

### Plantillas

Copie las plantillas de `workflow-templates/` al repositorio `.github` de la organización para que aparezcan en *Actions → New workflow*, o cópielas directamente al consumidor.

### Ejemplos de integración

| Ejemplo | Demuestra |
|---|---|
| [examples/java-maven](examples/java-maven/) | Build, tests, seguridad, imagen, push a ACR y uso de outputs. |
| [examples/terraform-azure](examples/terraform-azure/) | fmt/validate, Checkov, plan y apply con aprobación. |
| [examples/aks-deployment](examples/aks-deployment/) | OIDC, kubectl, despliegue, validación, health checks y rollback. |

Guía paso a paso: [docs/onboarding.md](docs/onboarding.md).

## Versionamiento

SemVer con un alias mayor móvil (`@v1`) y tags inmutables (`@v1.2.0`). En entornos regulados, fije la referencia por SHA. Ver [docs/versioning.md](docs/versioning.md) y [CHANGELOG.md](CHANGELOG.md).

## Seguridad

Mínimo privilegio, solo OIDC, sin `secrets: inherit`, acciones fijadas por SHA, inputs pasados por `env:` (sin inyección), gate antes de publicar y evidencias como artefactos. Ver [docs/security.md](docs/security.md), que incluye la matriz de compatibilidad con GitHub Free.

## Validación

```bash
./scripts/validate.sh            # local: lo que no esté instalado se marca SKIP
./scripts/validate.sh --strict   # CI: actionlint obligatorio
```

## Contribución

Ver [CONTRIBUTING.md](CONTRIBUTING.md) y [docs/standards.md](docs/standards.md).

## Troubleshooting

Ver [docs/troubleshooting.md](docs/troubleshooting.md).

## Roadmap

- Publicar `v1.0.0` y automatizar la creación de releases y el movimiento del alias `v1`.
- Pruebas end-to-end desde un repositorio consumidor contra infraestructura Azure de pruebas.
- SAST (CodeQL donde el plan lo permita, o una alternativa open source).
- Attestations de provenance y firma de imágenes.
- Verificación GPG de Maven.
- Dependabot para los pins de acciones de este repositorio.
- Soporte de GHCR como registry además de ACR.
