variable "name" { type = string }
variable "vpc_id" { type = string }
variable "gateway_port" { type = number }
variable "ai_service_port" { type = number }
variable "db_port" {
  type    = number
  default = 5432
}
