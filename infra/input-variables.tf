variable "resource_group_name" {
  type    = string
  default = "rg-elpris"
}

variable "location" {
  type    = string
  default = "denmarkeast"
}

variable "app_location" {
  type    = string
  default = "denmarkeast"
}

variable "project_name" {
  type    = string
  default = "elpris"
}

variable "acr_name" {
  type    = string
  default = "acrelpris"
}

variable "image_tag" {
  type    = string
  default = "latest"
}

# Snowflake credentials for the dashboard, e.g. { account = "...", user = "...", password = "..." }
# Set in infra/terraform.tfvars (gitignored). Never commit it.
variable "snowflake" {
  type      = map(string)
  sensitive = true
}
