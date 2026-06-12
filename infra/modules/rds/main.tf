# RDS PostgreSQL gestionado (decisions.md #2: dominio relacional, ACID, auditoría).
# Privado, cifrado en reposo (data_model.md: PII cifrada). El password lo genera Terraform
# (random_password) y viaja a Secrets Manager como parte de DATABASE_URL — nunca en el repo.

resource "aws_db_subnet_group" "this" {
  name       = var.name
  subnet_ids = var.subnet_ids
  tags       = { Name = var.name }
}

resource "aws_db_instance" "this" {
  identifier     = var.name
  engine         = "postgres"
  engine_version = var.engine_version
  instance_class = var.instance_class

  db_name  = var.db_name
  username = var.username
  password = var.password

  allocated_storage   = var.allocated_storage
  storage_encrypted   = true
  storage_type        = "gp3"

  db_subnet_group_name   = aws_db_subnet_group.this.name
  vpc_security_group_ids = [var.security_group_id]
  publicly_accessible    = false
  multi_az               = false

  skip_final_snapshot = true # scope dev; en prod: false + final snapshot + backups
  deletion_protection = false

  tags = { Name = var.name }
}
