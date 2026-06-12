# Security groups con privilegio mínimo de red. Cadena: internet → ALB público → gateway →
# ALB interno → ai-service; y gateway/ai-service → RDS. Cada salto solo acepta del anterior.
# Se definen en su propio módulo para que ALB y ECS los consuman sin ciclo de dependencias.

locals {
  egress_all = {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# 1) ALB público: acepta HTTP desde internet
resource "aws_security_group" "alb_public" {
  name   = "${var.name}-alb-public"
  vpc_id = var.vpc_id

  ingress {
    description = "HTTP desde internet"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = local.egress_all.from_port
    to_port     = local.egress_all.to_port
    protocol    = local.egress_all.protocol
    cidr_blocks = local.egress_all.cidr_blocks
  }
  tags = { Name = "${var.name}-alb-public" }
}

# 2) Tasks del gateway: solo desde el ALB público
resource "aws_security_group" "gateway_task" {
  name   = "${var.name}-gateway-task"
  vpc_id = var.vpc_id
  egress {
    from_port   = local.egress_all.from_port
    to_port     = local.egress_all.to_port
    protocol    = local.egress_all.protocol
    cidr_blocks = local.egress_all.cidr_blocks
  }
  tags = { Name = "${var.name}-gateway-task" }
}

resource "aws_security_group_rule" "gateway_from_alb" {
  type                     = "ingress"
  security_group_id        = aws_security_group.gateway_task.id
  from_port                = var.gateway_port
  to_port                  = var.gateway_port
  protocol                 = "tcp"
  source_security_group_id = aws_security_group.alb_public.id
}

# 3) ALB interno: solo desde las tasks del gateway
resource "aws_security_group" "alb_internal" {
  name   = "${var.name}-alb-internal"
  vpc_id = var.vpc_id
  egress {
    from_port   = local.egress_all.from_port
    to_port     = local.egress_all.to_port
    protocol    = local.egress_all.protocol
    cidr_blocks = local.egress_all.cidr_blocks
  }
  tags = { Name = "${var.name}-alb-internal" }
}

resource "aws_security_group_rule" "internal_alb_from_gateway" {
  type                     = "ingress"
  security_group_id        = aws_security_group.alb_internal.id
  from_port                = var.ai_service_port
  to_port                  = var.ai_service_port
  protocol                 = "tcp"
  source_security_group_id = aws_security_group.gateway_task.id
}

# 4) Tasks del ai-service: solo desde el ALB interno
resource "aws_security_group" "ai_service_task" {
  name   = "${var.name}-ai-service-task"
  vpc_id = var.vpc_id
  egress {
    from_port   = local.egress_all.from_port
    to_port     = local.egress_all.to_port
    protocol    = local.egress_all.protocol
    cidr_blocks = local.egress_all.cidr_blocks
  }
  tags = { Name = "${var.name}-ai-service-task" }
}

resource "aws_security_group_rule" "ai_service_from_alb" {
  type                     = "ingress"
  security_group_id        = aws_security_group.ai_service_task.id
  from_port                = var.ai_service_port
  to_port                  = var.ai_service_port
  protocol                 = "tcp"
  source_security_group_id = aws_security_group.alb_internal.id
}

# 5) RDS: 5432 solo desde gateway (tabla users) y ai-service (resto del dominio)
resource "aws_security_group" "rds" {
  name   = "${var.name}-rds"
  vpc_id = var.vpc_id
  egress {
    from_port   = local.egress_all.from_port
    to_port     = local.egress_all.to_port
    protocol    = local.egress_all.protocol
    cidr_blocks = local.egress_all.cidr_blocks
  }
  tags = { Name = "${var.name}-rds" }
}

resource "aws_security_group_rule" "rds_from_gateway" {
  type                     = "ingress"
  security_group_id        = aws_security_group.rds.id
  from_port                = var.db_port
  to_port                  = var.db_port
  protocol                 = "tcp"
  source_security_group_id = aws_security_group.gateway_task.id
}

resource "aws_security_group_rule" "rds_from_ai_service" {
  type                     = "ingress"
  security_group_id        = aws_security_group.rds.id
  from_port                = var.db_port
  to_port                  = var.db_port
  protocol                 = "tcp"
  source_security_group_id = aws_security_group.ai_service_task.id
}
