output "cluster_name" {
  value = aws_ecs_cluster.this.name
}

output "gateway_service" {
  value = aws_ecs_service.gateway.name
}

output "ai_service_service" {
  value = aws_ecs_service.ai_service.name
}
