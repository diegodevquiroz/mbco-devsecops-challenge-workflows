# Arquitectura

## Visión lógica

La plataforma es un repositorio central que **publica componentes versionados**. Los repositorios consumidores **los referencian**, sin copiarlos. La lógica del pipeline vive aquí; el consumidor declara *qué* quiere (inputs) y *con qué identidad* (secrets/OIDC).

```mermaid
flowchart LR
  subgraph Central["mbco-devsecops-challenge-workflows (tag v1)"]
    direction TB
    O["Orquestadores<br/>pull-request · build-scan-push<br/>deploy-validate · infra"]
    A["Atómicos<br/>java-build · security-scan · docker-build-push<br/>deploy-aks · validate-deployment<br/>terraform-plan · terraform-apply"]
    CA["Composite actions<br/>actions/*"]
    T["Workflow templates<br/>workflow-templates/*"]
    O -->|"uses: ./.github/workflows/*"| A
  end
  subgraph Consumers["Repositorios consumidores"]
    App["App Java/Maven"]
    Infra["Repo Terraform"]
    Custom["Jobs a medida"]
  end
  App -->|"uses: …/build-scan-push.yml@v1"| O
  Infra -->|"uses: …/infra.yml@v1"| O
  Custom -->|"uses: …/actions/trivy-scan@v1"| CA
  T -. "copiadas al repo .github de la org" .-> Consumers
  A -->|OIDC| Azure[("Azure: Entra ID · ACR · AKS · Storage tfstate")]
```

## Componentes y responsabilidades

| Capa | Responsabilidad | No hace |
|---|---|---|
| **Orquestadores** (`workflow_call`) | Encadenar atómicos con las puertas de calidad correctas (`needs` + condiciones). | Lógica de build o escaneo propia. |
| **Atómicos** (`workflow_call`) | Una capacidad completa en un job: build, escaneo, imagen, despliegue, plan, apply. | Decidir *cuándo* se ejecutan (lo decide el consumidor). |
| **Composite actions** | Steps reutilizables para jobs a medida. | Ser dependencia de los reusable workflows (ADR-003). |
| **Workflow templates** | Punto de partida de un consumidor nuevo. | Ejecutarse en este repositorio. |
| **platform-ci.yml** | Validar la propia plataforma (actionlint + `scripts/validate.sh`). | Ser consumido por terceros. |
| **Consumidor** | Triggers, `concurrency`, `permissions` del job llamador, secrets/vars, environments. | Mantener copias de la lógica del pipeline. |

## Flujo de ejecución (aplicación)

```mermaid
sequenceDiagram
  autonumber
  participant Dev as Desarrollador
  participant C as Repo consumidor
  participant P as Plataforma (v1)
  participant Az as Azure (OIDC)
  Dev->>C: Pull request
  C->>P: pull-request.yml
  P-->>C: java-build + security-scan (sin credenciales)
  Dev->>C: Merge a main
  C->>P: build-scan-push.yml
  P->>P: java-build ∥ security-scan
  P->>P: docker-build-push: build → Trivy → SBOM → gate
  P->>Az: azure/login (token OIDC) → az acr login → push
  P-->>C: outputs image-ref-digest
  C->>P: deploy-validate.yml (image = digest, environment)
  P->>Az: aks-set-context → apply → rollout → health check
```

Infraestructura: `infra.yml` → `security-scan` (Checkov) → `terraform-plan` (publica `tfplan`) → `terraform-apply` (solo si `apply: true`, hay cambios y el environment lo aprueba).

## Dependencias externas

| Dependencia | Uso | Control |
|---|---|---|
| Acciones `actions/*`, `docker/*`, `azure/*`, `hashicorp/*`, `aquasecurity/setup-trivy` | Pasos de los workflows | Fijadas por SHA de 40 caracteres con comentario de versión. |
| Trivy (`v0.76.2`), Checkov (`3.4.14`), Terraform (`1.17.2`), kubectl (`v1.37.3`) | Herramientas | Versiones exactas como input con default; se pueden sobrescribir. |
| Maven (opcional) | Build | Descargado de `archive.apache.org` con verificación SHA-512. |
| Runners `ubuntu-latest` | Ejecución | Azure CLI, Docker, jq y shellcheck preinstalados en la imagen de GitHub. |

## Decisiones arquitectónicas (ADR)

**ADR-001: reusable workflows planos en `.github/workflows/`.** GitHub no resuelve reusable workflows en subdirectorios. El antiguo `.github/workflows/reusable/` se aplanó y la copia obsoleta `workflows/` de la raíz se eliminó.

**ADR-002: dos capas, atómicos y orquestadores.** Los cuatro workflows de nivel superior originales (`pull-request`, `build-scan-push`, `deploy-validate`, `infra`) intentaban llamar a reusable workflows como *steps*, algo que GitHub no permite, y además se disparaban en este repositorio, que no tiene código de aplicación. Se convirtieron en orquestadores `workflow_call`, que es como ya intenta consumirlos `mbco-devsecops-challenge-app`. El consumidor elige entre la granularidad fina (atómicos) o el pipeline estándar (orquestadores).

**ADR-003: los reusable workflows no dependen de las composite actions.** Dentro de un reusable workflow llamado desde otro repositorio, `uses: ./actions/x` apunta al workspace del consumidor. La alternativa, `owner/repo/actions/x@ref`, obliga a fijar un owner y una ref en el código y desacopla la versión de la acción de la del workflow. Se aceptó una duplicación acotada (instalación de Maven y lógica de Trivy) a cambio de que cada versión del repositorio sea autocontenida. Las composite actions sirven a los jobs a medida.

**ADR-004: solo OIDC hacia Azure.** Se eliminó `AZURE_CLIENT_SECRET`, que además se declaraba como requerido sin usarse. Los contratos solo piden identificadores (`client-id`, `tenant-id`, `subscription-id`). Ver [azure-oidc.md](azure-oidc.md).

**ADR-005: no se publica nada que no haya pasado los controles.** `docker-build-push` construye en local, escanea, aplica la política y solo entonces hace push. `build-scan-push` no construye la imagen si fallan los tests o el escaneo de dependencias. Se despliega por digest.

**ADR-006: evidencias como artefactos y no como SARIF en Code Scanning.** Subir SARIF requiere `security-events: write` y, en repos privados, GitHub Code Security. Para no excluir a GitHub Free, los reportes JSON/SARIF/SBOM se publican como artefactos. Ver [security.md](security.md#code-scanning-y-sarif).

**ADR-007: las plantillas viven en `workflow-templates/` en la raíz.** GitHub solo muestra plantillas desde el repositorio `.github` de una **organización**, en `workflow-templates/` de la raíz (no en `.github/workflow-templates/`). Se mantienen con esa ruta para poder sincronizarlas sin cambios. Ver [workflow-templates.md](workflow-templates.md).

**ADR-008: apply opcional y siempre del plan guardado.** `infra.yml` no aplica por defecto. `terraform-apply.yml` aplica exactamente el `tfplan` revisado de la misma ejecución, con concurrency serializada y environment opcional para aprobación.
