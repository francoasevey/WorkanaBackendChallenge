variable "name" { type = string }

variable "secret_names" {
  description = "Nombres de los secretos (no sensible: habilita for_each)"
  type        = list(string)
}

variable "secret_values" {
  description = "Mapa nombre→valor (sensible). Los valores NUNCA se commitean."
  type        = map(string)
  sensitive   = true
}
