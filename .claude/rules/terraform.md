---
paths:
  - "**/*.tf"
  - "**/*.tfvars*"
  - ".github/workflows/terraform-*.yml"
  - ".github/workflows/infra.yml"
  - "examples/terraform-azure/**"
---
# Terraform

- Formateo: `terraform fmt -recursive` antes de proponer un cambio; CI ejecuta `fmt -check`.
- Validación local sin credenciales: `terraform init -backend=false && terraform validate`.
- Versiones: `required_version` y providers con restricción (`~>`); el lockfile se versiona en los consumidores.
- Backend: `azurerm` remoto con `use_oidc=true` y `use_azuread_auth=true`; configuración parcial vía `backend-config`. Nunca estado local en CI.
- Plan: `-detailed-exitcode -out=tfplan`; apply solo del plan guardado de la misma ejecución.
- State: nunca editar, mover ni borrar recursos del estado sin autorización explícita. Nunca commitear `*.tfstate`, `tfplan` ni `*.tfvars` con valores reales.
- Idempotencia: sin `local-exec` ni recursos que cambien en cada plan.
- IaC security: Checkov antes del plan; las supresiones con `#checkov:skip=ID:motivo`.
- **No ejecutar `terraform apply`, `destroy`, `import` ni `state rm` sin autorización explícita del usuario.**
