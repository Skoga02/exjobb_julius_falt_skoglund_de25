resource "azurerm_service_plan" "asp" {
  name                = "${var.project_name}-asp"
  resource_group_name = azurerm_resource_group.rg.name
  location            = var.app_location
  os_type             = "Linux"
  sku_name            = "B1"
}

resource "azurerm_linux_web_app" "webapp" {
  name                = "${var.project_name}-dashboard-${random_string.suffix.result}"
  resource_group_name = azurerm_resource_group.rg.name
  location            = var.app_location
  service_plan_id     = azurerm_service_plan.asp.id

  site_config {
    websockets_enabled = true 
    application_stack {
      docker_image_name        = "dashboard:${var.image_tag}"
      docker_registry_url      = "https://${azurerm_container_registry.acr.login_server}"
      docker_registry_username = azurerm_container_registry.acr.admin_username
      docker_registry_password = azurerm_container_registry.acr.admin_password
    }
  }


  app_settings = merge(
    {
      "WEBSITES_PORT"    = "8501"
      "DOCKER_ENABLE_CI" = "true" # pull the new image when we push to ACR
    },
    { for k, v in var.snowflake : "SNOWFLAKE_${upper(k)}" => v }
  )
}