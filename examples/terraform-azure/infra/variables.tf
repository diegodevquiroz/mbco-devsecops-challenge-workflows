variable "resource_group_name" {
  description = "Nombre del resource group de ejemplo."
  type        = string
  default     = "rg-devsecops-example"
}

variable "location" {
  description = "Región de Azure."
  type        = string
  default     = "eastus2"
}

variable "tags" {
  description = "Etiquetas comunes."
  type        = map(string)
  default = {
    managed-by = "terraform"
    workload   = "devsecops-platform-example"
  }
}
