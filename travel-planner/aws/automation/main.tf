# Run once after the main stack. This login role survives the classroom Off action.
terraform {
  required_version = ">= 1.10"
  backend "s3" {}
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.71" }
  }
}
variable "region" { default = "ap-south-1" }
variable "name" { default = "bia-travel-classroom" }
# GitHub reports this repository's immutable OIDC subject prefix, including IDs.
variable "github_subject_prefix" { default = "repo:jadenitishraj@19472841/bia-batch-july@1328816833" }
provider "aws" {
  region = var.region
  default_tags { tags = { Project = var.name } }
}
# Reuse the account's shared GitHub provider; never replace or delete it.
data "aws_iam_openid_connect_provider" "github" { url = "https://token.actions.githubusercontent.com" }
resource "aws_iam_role" "github" {
  name = "${var.name}-github"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = data.aws_iam_openid_connect_provider.github.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = { StringEquals = {
        "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
        "token.actions.githubusercontent.com:sub" = "${var.github_subject_prefix}:environment:travel-planner-classroom"
      } }
    }]
  })
}
# Generated from this deployment's state, containing resource ARNs, never API keys.
resource "aws_iam_role_policy" "deployment" {
  name   = "classroom-deploy-and-off"
  role   = aws_iam_role.github.name
  policy = file("${path.module}/permissions.json")
}
resource "aws_eks_access_entry" "github" {
  cluster_name  = var.name
  principal_arn = aws_iam_role.github.arn
}
resource "aws_eks_access_policy_association" "github" {
  cluster_name  = var.name
  principal_arn = aws_iam_role.github.arn
  policy_arn    = "arn:aws:eks::aws:cluster-access-policy/AmazonEKSClusterAdminPolicy"
  access_scope { type = "cluster" }
  depends_on = [aws_eks_access_entry.github]
}
output "role_arn" { value = aws_iam_role.github.arn }
