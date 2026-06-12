# ── Identidad / región ─────────────────────────────────────────────────────
variable "project" {
  type    = string
  default = "ai-doc-intelligence"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "availability_zones" {
  description = "AZs (lista, no data source: mantiene plan reproducible sin credenciales)"
  type        = list(string)
  default     = ["us-east-1a", "us-east-1b"]
}

# ── Networking ──────────────────────────────────────────────────────────────
variable "vpc_cidr" {
  type    = string
  default = "10.0.0.0/16"
}

variable "public_subnet_cidrs" {
  type    = list(string)
  default = ["10.0.0.0/24", "10.0.1.0/24"]
}

variable "private_subnet_cidrs" {
  type    = list(string)
  default = ["10.0.10.0/24", "10.0.11.0/24"]
}

# ── Puertos de los servicios ────────────────────────────────────────────────
variable "gateway_port" {
  type    = number
  default = 8080
}

variable "ai_service_port" {
  type    = number
  default = 8000
}

# ── Imágenes (ECR). Placeholders; el deploy real apunta a tags publicados ─────
variable "gateway_image" {
  type    = string
  default = "REPLACE_ME.dkr.ecr.us-east-1.amazonaws.com/gateway:latest"
}

variable "ai_service_image" {
  type    = string
  default = "REPLACE_ME.dkr.ecr.us-east-1.amazonaws.com/ai-service:latest"
}

# ── Sizing Fargate ──────────────────────────────────────────────────────────
variable "gateway_cpu" {
  type    = number
  default = 256
}

variable "gateway_memory" {
  type    = number
  default = 512
}

variable "ai_service_cpu" {
  type    = number
  default = 512
}

variable "ai_service_memory" {
  type    = number
  default = 1024
}

variable "desired_count" {
  type    = number
  default = 1
}

# ── RDS PostgreSQL ──────────────────────────────────────────────────────────
variable "db_name" {
  type    = string
  default = "ai_docs"
}

variable "db_username" {
  type    = string
  default = "postgres"
}

variable "db_instance_class" {
  type    = string
  default = "db.t3.micro"
}

variable "db_allocated_storage" {
  type    = number
  default = 20
}

variable "db_engine_version" {
  type    = string
  default = "16.3"
}

# ── Config no sensible de la app (config vs code: runbook.md) ─────────────────
variable "llm_provider" {
  type    = string
  default = "mock"
}

variable "vector_store" {
  type    = string
  default = "mock"
}

variable "pinecone_index" {
  type    = string
  default = "ai-doc-intelligence"
}

# ── Secretos (sensibles). Vacíos por default; se proveen vía tfvars gitignored
#    o TF_VAR_*. NUNCA se commitean. JWT_SECRET y password de DB se generan. ───
variable "anthropic_api_key" {
  type      = string
  default   = ""
  sensitive = true
}

variable "gemini_api_key" {
  type      = string
  default   = ""
  sensitive = true
}

variable "pinecone_api_key" {
  type      = string
  default   = ""
  sensitive = true
}
