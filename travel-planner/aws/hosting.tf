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
