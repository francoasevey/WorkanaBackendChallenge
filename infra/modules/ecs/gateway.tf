# Gateway (Node): borde público. Env no sensible inline; JWT_SECRET y DATABASE_URL inyectados
# desde Secrets Manager (valueFrom = ARN). En la task definition no hay valores en plano.

resource "aws_ecs_task_definition" "gateway" {
  family                   = "${var.name}-gateway"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.gateway_cpu
  memory                   = var.gateway_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn

  container_definitions = jsonencode([
    {
      name      = "gateway"
      image     = var.gateway_image
      essential = true
      portMappings = [{ containerPort = var.gateway_port, protocol = "tcp" }]
      environment = [
        { name = "PORT", value = tostring(var.gateway_port) },
        { name = "AI_SERVICE_URL", value = var.ai_service_internal_url },
      ]
      secrets = [
        { name = "JWT_SECRET", valueFrom = var.secret_arns["JWT_SECRET"] },
        { name = "DATABASE_URL", valueFrom = var.secret_arns["DATABASE_URL"] },
      ]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.gateway.name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "gateway"
        }
      }
    }
  ])
}

resource "aws_ecs_service" "gateway" {
  name            = "${var.name}-gateway"
  cluster         = aws_ecs_cluster.this.id
  task_definition = aws_ecs_task_definition.gateway.arn
  desired_count   = var.desired_count
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = var.private_subnet_ids
    security_groups  = [var.gateway_sg_id]
    assign_public_ip = false
  }

  load_balancer {
    target_group_arn = var.gateway_target_group
    container_name   = "gateway"
    container_port   = var.gateway_port
  }
}
