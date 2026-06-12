# Orquestación de la infra. Cada módulo mapea 1:1 con el target de architecture.md:
# VPC → ALBs → ECS Fargate (gateway público + ai-service interno) → RDS, con secretos en
# Secrets Manager inyectados por IAM. La justificación de Fargate vs EKS/Lambda está en
# decisions.md #5.

locals {
  name = "${var.project}-${var.environment}"
}

# ── Credenciales generadas (nunca en el repo, ver runbook.md) ─────────────────
resource "random_password" "db" {
  length  = 24
  special = false
}

resource "random_password" "jwt" {
  length  = 48
  special = false
}

locals {
  database_url = "postgresql://${var.db_username}:${random_password.db.result}@${module.rds.endpoint}:${module.rds.port}/${var.db_name}"

  # Nombres de secretos (no sensibles → usables en for_each del módulo secrets).
  secret_names = [
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "PINECONE_API_KEY",
    "JWT_SECRET",
    "DATABASE_URL",
  ]

  secret_values = {
    ANTHROPIC_API_KEY = var.anthropic_api_key
    GEMINI_API_KEY    = var.gemini_api_key
    PINECONE_API_KEY  = var.pinecone_api_key
    JWT_SECRET        = random_password.jwt.result
    DATABASE_URL      = local.database_url
  }
}

# ── Networking ────────────────────────────────────────────────────────────────
module "vpc" {
  source               = "./modules/vpc"
  name                 = local.name
  vpc_cidr             = var.vpc_cidr
  public_subnet_cidrs  = var.public_subnet_cidrs
  private_subnet_cidrs = var.private_subnet_cidrs
  availability_zones   = var.availability_zones
}

# ── Security groups (separados para evitar ciclos ALB↔ECS) ──────────────────────
module "security" {
  source          = "./modules/security"
  name            = local.name
  vpc_id          = module.vpc.vpc_id
  gateway_port    = var.gateway_port
  ai_service_port = var.ai_service_port
}

# ── ALB público para el gateway ─────────────────────────────────────────────────
module "alb_public" {
  source            = "./modules/alb"
  name              = "${local.name}-gw"
  internal          = false
  vpc_id            = module.vpc.vpc_id
  subnet_ids        = module.vpc.public_subnet_ids
  security_group_id = module.security.alb_public_sg_id
  listener_port     = 80
  target_port       = var.gateway_port
  health_check_path = "/health"
}

# ── ALB interno para el ai-service (gateway → ai-service) ────────────────────────
module "alb_internal" {
  source            = "./modules/alb"
  name              = "${local.name}-ai"
  internal          = true
  vpc_id            = module.vpc.vpc_id
  subnet_ids        = module.vpc.private_subnet_ids
  security_group_id = module.security.alb_internal_sg_id
  listener_port     = var.ai_service_port
  target_port       = var.ai_service_port
  health_check_path = "/health"
}

# ── RDS PostgreSQL gestionado (privado) ─────────────────────────────────────────
module "rds" {
  source            = "./modules/rds"
  name              = local.name
  db_name           = var.db_name
  username          = var.db_username
  password          = random_password.db.result
  instance_class    = var.db_instance_class
  allocated_storage = var.db_allocated_storage
  engine_version    = var.db_engine_version
  subnet_ids        = module.vpc.private_subnet_ids
  security_group_id = module.security.rds_sg_id
}

# ── Secrets Manager (cifrado; inyectado a ECS por IAM) ──────────────────────────
module "secrets" {
  source        = "./modules/secrets"
  name          = local.name
  secret_names  = local.secret_names
  secret_values = local.secret_values
}

# ── ECS Fargate: cluster + services gateway/ai-service ──────────────────────────
module "ecs" {
  source      = "./modules/ecs"
  name        = local.name
  aws_region  = var.aws_region
  cluster_tag = local.name

  private_subnet_ids = module.vpc.private_subnet_ids
  secret_arns        = module.secrets.secret_arns

  # gateway
  gateway_image          = var.gateway_image
  gateway_port           = var.gateway_port
  gateway_cpu            = var.gateway_cpu
  gateway_memory         = var.gateway_memory
  gateway_sg_id          = module.security.gateway_task_sg_id
  gateway_target_group   = module.alb_public.target_group_arn
  ai_service_internal_url = "http://${module.alb_internal.dns_name}:${var.ai_service_port}"

  # ai-service
  ai_service_image        = var.ai_service_image
  ai_service_port         = var.ai_service_port
  ai_service_cpu          = var.ai_service_cpu
  ai_service_memory       = var.ai_service_memory
  ai_service_sg_id        = module.security.ai_service_task_sg_id
  ai_service_target_group = module.alb_internal.target_group_arn

  # config no sensible
  llm_provider   = var.llm_provider
  vector_store   = var.vector_store
  pinecone_index = var.pinecone_index

  desired_count = var.desired_count

  depends_on = [module.alb_public, module.alb_internal]
}
