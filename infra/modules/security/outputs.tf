output "alb_public_sg_id" { value = aws_security_group.alb_public.id }
output "gateway_task_sg_id" { value = aws_security_group.gateway_task.id }
output "alb_internal_sg_id" { value = aws_security_group.alb_internal.id }
output "ai_service_task_sg_id" { value = aws_security_group.ai_service_task.id }
output "rds_sg_id" { value = aws_security_group.rds.id }
