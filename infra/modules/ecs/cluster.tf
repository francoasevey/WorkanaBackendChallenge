# Cluster Fargate (decisions.md #5: serverless sin gestionar nodos, escala bajo demanda,
# latencia predecible para inferencia interactiva). Log groups por servicio (observabilidad,
# architecture.md): logs estructurados, nunca contenido crudo ni PII.

resource "aws_ecs_cluster" "this" {
  name = var.name
  setting {
    name  = "containerInsights"
    value = "enabled"
  }
  tags = { Name = var.cluster_tag }
}

resource "aws_cloudwatch_log_group" "gateway" {
  name              = "/ecs/${var.name}/gateway"
  retention_in_days = 14
}

resource "aws_cloudwatch_log_group" "ai_service" {
  name              = "/ecs/${var.name}/ai-service"
  retention_in_days = 14
}
