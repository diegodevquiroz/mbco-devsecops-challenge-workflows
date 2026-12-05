# La suscripción se toma de ARM_SUBSCRIPTION_ID (lo exporta terraform-plan/apply desde el secret).
provider "azurerm" {
  features {}
}

resource "azurerm_resource_group" "this" {
  name     = var.resource_group_name
  location = var.location
  tags     = var.tags
}
