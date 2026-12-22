output "acr_name" {
  value = azurerm_container_registry.acr.name
}

output "acr_login_server" {
  value = azurerm_container_registry.acr.login_server
}

output "webapp_name" {
  value = azurerm_linux_web_app.webapp.name
}

output "dashboard_url" {
  value = "https://${azurerm_linux_web_app.webapp.default_hostname}"
}
