output "gateway_url" {
  description = "URL pública del gateway (DNS del ALB internet-facing)"
  value       = "http://${module.alb_public.dns_name}"
}

output "ai_service_internal_url" {
  description = "URL interna del ai-service (ALB interno, solo alcanzable desde el gateway)"
  value       = "http://${module.alb_internal.dns_name}:${var.ai_service_port}"
}

output "rds_endpoint" {
  description = "Endpoint de la instancia RDS PostgreSQL (privado)"
  value       = module.rds.endpoint
}

output "ecs_cluster" {
  value = module.ecs.cluster_name
}

output "secret_arns" {
  description = "ARNs de los secretos en Secrets Manager (sin valores)"
  value       = module.secrets.secret_arns
}
