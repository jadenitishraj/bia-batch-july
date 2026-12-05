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
