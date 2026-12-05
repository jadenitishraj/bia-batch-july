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
  policy = file("${path.module}/load-balancer-policy.json")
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
