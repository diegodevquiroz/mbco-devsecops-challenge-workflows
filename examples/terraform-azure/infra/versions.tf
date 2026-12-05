terraform {
  required_version = ">= 1.9.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }

  # Configuración parcial: los valores llegan por `backend-config` desde el workflow.
  # Autenticación con OIDC y Entra ID (sin access keys): use_oidc=true, use_azuread_auth=true.
  backend "azurerm" {}
}
