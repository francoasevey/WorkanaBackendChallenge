# Secrets Manager: una entrada por secreto. ECS los inyecta como env vars en runtime vía el
# task execution role (runbook.md). En ningún punto (repo, imagen, logs) aparece el valor en
# plano. for_each itera sobre los NOMBRES (no sensibles); el valor se busca en el mapa sensible.

resource "aws_secretsmanager_secret" "this" {
  for_each = toset(var.secret_names)
  name     = "${var.name}/${each.key}"
  tags     = { Name = "${var.name}/${each.key}" }
}

resource "aws_secretsmanager_secret_version" "this" {
  for_each      = toset(var.secret_names)
  secret_id     = aws_secretsmanager_secret.this[each.key].id
  secret_string = var.secret_values[each.key]
}
