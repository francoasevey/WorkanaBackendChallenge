# ai-service (Python/FastAPI): interno. Config no sensible (LLM_PROVIDER, VECTOR_STORE,
# PINECONE_INDEX) inline; API keys y DATABASE_URL desde Secrets Manager. Corre en subnets
# privadas, solo alcanzable vía el ALB interno desde el gateway.

resource "aws_ecs_task_definition" "ai_service" {
  family                   = "${var.name}-ai-service"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.ai_service_cpu
  memory                   = var.ai_service_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn

  container_definitions = jsonencode([
    {
      name      = "ai-service"
      image     = var.ai_service_image
      essential = true
      portMappings = [{ containerPort = var.ai_service_port, protocol = "tcp" }]
      environment = [
        { name = "LLM_PROVIDER", value = var.llm_provider },
        { name = "VECTOR_STORE", value = var.vector_store },
        { name = "PINECONE_INDEX", value = var.pinecone_index },
      ]
      secrets = [
        { name = "ANTHROPIC_API_KEY", valueFrom = var.secret_arns["ANTHROPIC_API_KEY"] },
        { name = "GEMINI_API_KEY", valueFrom = var.secret_arns["GEMINI_API_KEY"] },
        { name = "PINECONE_API_KEY", valueFrom = var.secret_arns["PINECONE_API_KEY"] },
        { name = "DATABASE_URL", valueFrom = var.secret_arns["DATABASE_URL"] },
      ]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.ai_service.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "ai-service"
        }
      }
    }
  ])
}

resource "aws_ecs_service" "ai_service" {
  name            = "${var.name}-ai-service"
  cluster         = aws_ecs_cluster.this.id
  task_definition = aws_ecs_task_definition.ai_service.arn
  desired_count   = var.desired_count
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = var.private_subnet_ids
    security_groups  = [var.ai_service_sg_id]
    assign_public_ip = false
  }

  load_balancer {
    target_group_arn = var.ai_service_target_group
    container_name   = "ai-service"
    container_port   = var.ai_service_port
  }
}
