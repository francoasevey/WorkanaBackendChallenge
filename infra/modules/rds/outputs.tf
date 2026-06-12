output "endpoint" {
  description = "Host de la instancia (sin puerto)"
  value       = aws_db_instance.this.address
}

output "port" {
  value = aws_db_instance.this.port
}
