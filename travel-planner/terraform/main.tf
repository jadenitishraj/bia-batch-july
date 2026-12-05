# 1. Settings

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

# 2. Network and Kubernetes cluster

# Standard modules keep the classroom settings visible without repeating AWS boilerplate.
module "network" {
  source                  = "terraform-aws-modules/vpc/aws"
  version                 = "6.9.0"
  name                    = var.name
  cidr                    = "10.76.0.0/16"
  azs                     = slice(data.aws_availability_zones.available.names, 0, 2)
  public_subnets          = ["10.76.1.0/24", "10.76.2.0/24"]
  map_public_ip_on_launch = true
  enable_nat_gateway      = false
  public_subnet_tags      = { "kubernetes.io/role/elb" = "1" }
  tags                    = { Project = var.name }
}
module "cluster" {
  source                                   = "terraform-aws-modules/eks/aws"
  version                                  = "21.30.2"
  name                                     = var.name
  kubernetes_version                       = "1.36"
  endpoint_public_access                   = true
  enable_cluster_creator_admin_permissions = true
  create_kms_key                           = false
  encryption_config                        = null
  vpc_id                                   = module.network.vpc_id
  subnet_ids                               = module.network.public_subnets
  upgrade_policy                           = { support_type = "STANDARD" }
  eks_managed_node_groups = {
    classroom = {
      ami_type                   = "AL2023_ARM_64_STANDARD"
      instance_types             = ["t4g.medium"]
      min_size                   = 1
      max_size                   = 1
      desired_size               = 1
      iam_role_attach_cni_policy = true
    }
  }
  addons = {
    vpc-cni                = { before_compute = true }
    kube-proxy             = { before_compute = true }
    coredns                = {}
    eks-pod-identity-agent = {}
    aws-ebs-csi-driver = {
      pod_identity_association = [{ role_arn = aws_iam_role.disk.arn, service_account = "ebs-csi-controller-sa" }]
    }
  }
  node_security_group_additional_rules = {
    api = { type = "ingress", protocol = "tcp", from_port = 8002, to_port = 8002, source_security_group_id = aws_security_group.load_balancer.id }
  }
  tags = { Project = var.name }
}

# 3. Disk and load-balancer permissions

locals {
  pod_trust = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Service = "pods.eks.amazonaws.com" }, Action = ["sts:AssumeRole", "sts:TagSession"] }] })
}
resource "aws_iam_role" "disk" {
  name               = "${var.name}-disk"
  assume_role_policy = local.pod_trust
}
resource "aws_iam_role_policy_attachment" "disk" {
  role       = aws_iam_role.disk.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonEBSCSIDriverPolicy"
}
resource "aws_iam_role" "load_balancer" {
  name               = "${var.name}-load-balancer"
  assume_role_policy = local.pod_trust
}
# This is the controller's published AWS permission policy, kept separately.
resource "aws_iam_policy" "load_balancer" {
  name   = "${var.name}-load-balancer"
  policy = file("${path.module}/../scripts/load-balancer-policy.json")
}
resource "aws_iam_role_policy_attachment" "load_balancer" {
  role       = aws_iam_role.load_balancer.name
  policy_arn = aws_iam_policy.load_balancer.arn
}
resource "aws_eks_pod_identity_association" "load_balancer" {
  cluster_name    = module.cluster.cluster_name
  namespace       = "kube-system"
  service_account = "aws-load-balancer-controller"
  role_arn        = aws_iam_role.load_balancer.arn
}

# 4. Frontend hosting, image storage, and settings

resource "aws_ecr_repository" "backend" {
  name                 = "${var.name}-backend"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = true
  image_scanning_configuration { scan_on_push = true }
}
resource "aws_secretsmanager_secret" "settings" {
  name                    = "${var.name}-settings"
  recovery_window_in_days = 0
}
resource "aws_amplify_app" "frontend" {
  name     = var.name
  platform = "WEB"
  # GitHub Actions uploads the built frontend. Amplify does not rebuild it.
  custom_rule {
    source = "/api/<*>"
    target = "https://${aws_cloudfront_distribution.api.domain_name}/api/<*>"
    status = "200"
  }
}
resource "aws_amplify_branch" "frontend" {
  app_id            = aws_amplify_app.frontend.id
  branch_name       = "classroom"
  enable_auto_build = false
}

# 5. Backend HTTPS address

data "aws_ec2_managed_prefix_list" "cloudfront" {
  name = "com.amazonaws.global.cloudfront.origin-facing"
}
resource "aws_security_group" "load_balancer" {
  name   = "${var.name}-load-balancer"
  vpc_id = module.network.vpc_id
  ingress {
    from_port       = 80
    to_port         = 80
    protocol        = "tcp"
    prefix_list_ids = [data.aws_ec2_managed_prefix_list.cloudfront.id]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "aws_lb" "api" {
  name               = "${var.name}-api"
  internal           = true
  load_balancer_type = "application"
  subnets            = module.network.public_subnets
  security_groups    = [aws_security_group.load_balancer.id]
}
resource "aws_lb_target_group" "api" {
  name        = "${var.name}-api"
  port        = 8002
  protocol    = "HTTP"
  target_type = "ip"
  vpc_id      = module.network.vpc_id
  health_check { path = "/api/health" }
}
resource "aws_lb_listener" "api" {
  load_balancer_arn = aws_lb.api.arn
  port              = 80
  protocol          = "HTTP"
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.api.arn
  }
}
# A generated CloudFront HTTPS address avoids buying a domain or creating DNS records.
# Its private VPC connection reaches the internal load balancer.
resource "aws_cloudfront_vpc_origin" "api" {
  vpc_origin_endpoint_config {
    name                   = "${var.name}-api"
    arn                    = aws_lb.api.arn
    http_port              = 80
    https_port             = 443
    origin_protocol_policy = "http-only"
    origin_ssl_protocols {
      items    = ["TLSv1.2"]
      quantity = 1
    }
  }
}
data "aws_cloudfront_cache_policy" "api" { name = "Managed-CachingDisabled" }
data "aws_cloudfront_origin_request_policy" "api" { name = "Managed-AllViewerExceptHostHeader" }
resource "aws_cloudfront_distribution" "api" {
  enabled     = true
  comment     = "${var.name} API HTTPS"
  price_class = "PriceClass_100"
  origin {
    origin_id   = "backend"
    domain_name = aws_lb.api.dns_name
    vpc_origin_config {
      vpc_origin_id       = aws_cloudfront_vpc_origin.api.id
      origin_read_timeout = 60
    }
  }
  default_cache_behavior {
    target_origin_id         = "backend"
    viewer_protocol_policy   = "https-only"
    allowed_methods          = ["GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"]
    cached_methods           = ["GET", "HEAD"]
    cache_policy_id          = data.aws_cloudfront_cache_policy.api.id
    origin_request_policy_id = data.aws_cloudfront_origin_request_policy.api.id
  }
  restrictions {
    geo_restriction { restriction_type = "none" }
  }
  viewer_certificate { cloudfront_default_certificate = true }
}

# 6. Budget alerts

resource "aws_sns_topic" "budget" { name = "${var.name}-budget" }
resource "aws_sns_topic_policy" "budget" {
  arn    = aws_sns_topic.budget.arn
  policy = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Service = "budgets.amazonaws.com" }, Action = "SNS:Publish", Resource = aws_sns_topic.budget.arn, Condition = { StringEquals = { "aws:SourceAccount" = data.aws_caller_identity.current.account_id } } }] })
}
resource "aws_budgets_budget" "classroom" {
  name         = var.name
  budget_type  = "COST"
  limit_amount = tostring(var.budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
  # Account-wide: also catches otherwise easy-to-miss supporting services.
  dynamic "notification" {
    for_each = [50, 80, 100]
    content {
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      notification_type          = "ACTUAL"
      subscriber_email_addresses = var.budget_email == "" ? [] : [var.budget_email]
      subscriber_sns_topic_arns  = [aws_sns_topic.budget.arn]
    }
  }
  depends_on = [aws_sns_topic_policy.budget]
}

# 7. Addresses used by the deployment scripts

output "region" { value = var.region }
output "cluster_name" { value = module.cluster.cluster_name }
output "vpc_id" { value = module.network.vpc_id }
output "image_repository" { value = aws_ecr_repository.backend.repository_url }
output "settings_secret" { value = aws_secretsmanager_secret.settings.arn }
output "target_group" { value = aws_lb_target_group.api.arn }
output "frontend_app" { value = aws_amplify_app.frontend.id }
output "frontend_url" { value = "https://${aws_amplify_branch.frontend.branch_name}.${aws_amplify_app.frontend.default_domain}" }
output "api_url" { value = "https://${aws_cloudfront_distribution.api.domain_name}" }
output "budget_topic" { value = aws_sns_topic.budget.arn }
