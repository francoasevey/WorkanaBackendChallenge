provider "aws" {
  region = var.aws_region

  # Esta infraestructura está DEFINIDA, no desplegada (ver runbook.md). Estos skips permiten
  # init/validate/plan sin credenciales reales. En un deploy real se quitan y las credenciales
  # llegan por IAM role / SSO; nunca hardcodeadas.
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true

  default_tags {
    tags = {
      Project     = var.project
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}
