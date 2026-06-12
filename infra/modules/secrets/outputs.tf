output "secret_arns" {
  description = "Mapa nombre→ARN (los ARNs no son sensibles; los valores nunca se exponen)"
  value       = { for k, s in aws_secretsmanager_secret.this : k => s.arn }
}
