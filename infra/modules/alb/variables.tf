variable "name" { type = string }
variable "internal" { type = bool }
variable "vpc_id" { type = string }
variable "subnet_ids" { type = list(string) }
variable "security_group_id" { type = string }
variable "listener_port" { type = number }
variable "target_port" { type = number }
variable "health_check_path" {
  type    = string
  default = "/health"
}
