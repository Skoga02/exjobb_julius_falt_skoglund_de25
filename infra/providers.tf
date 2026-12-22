terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.4"
    }
    random = {
      source = "hashicorp/random"
    }
  }
  required_version = ">= 1.5"
}

provider "azurerm" {
  features {}
}
