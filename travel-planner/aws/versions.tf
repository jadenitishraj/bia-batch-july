terraform {
  required_version = ">= 1.10"
  backend "s3" {}
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.71" }
  }
}
provider "aws" {
  region = var.region
  default_tags { tags = { Project = var.name, Purpose = "classroom" } }
}
variable "region" { default = "ap-south-1" }
variable "name" { default = "bia-travel-classroom" }
variable "budget_usd" { default = 30 }
variable "budget_email" {
  default   = ""
  sensitive = true
}
data "aws_caller_identity" "current" {}
data "aws_availability_zones" "available" { state = "available" }
