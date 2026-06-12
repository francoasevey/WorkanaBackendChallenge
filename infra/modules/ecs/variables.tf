variable "name" { type = string }
variable "aws_region" { type = string }
variable "cluster_tag" { type = string }

variable "private_subnet_ids" { type = list(string) }
variable "secret_arns" {
  description = "Mapa nombre→ARN de Secrets Manager"
  type        = map(string)
}

variable "desired_count" { type = number }

# gateway
variable "gateway_image" { type = string }
variable "gateway_port" { type = number }
variable "gateway_cpu" { type = number }
variable "gateway_memory" { type = number }
variable "gateway_sg_id" { type = string }
variable "gateway_target_group" { type = string }
variable "ai_service_internal_url" { type = string }

# ai-service
variable "ai_service_image" { type = string }
variable "ai_service_port" { type = number }
variable "ai_service_cpu" { type = number }
variable "ai_service_memory" { type = number }
variable "ai_service_sg_id" { type = string }
variable "ai_service_target_group" { type = string }

# config no sensible
variable "llm_provider" { type = string }
variable "vector_store" { type = string }
variable "pinecone_index" { type = string }
