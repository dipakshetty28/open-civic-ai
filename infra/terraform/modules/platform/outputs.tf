output "application_url" { value = "https://${var.domain_name}" }
output "cloudfront_distribution_id" { value = aws_cloudfront_distribution.main.id }
output "alb_arn" { value = aws_lb.main.arn }
output "ecs_cluster_name" { value = aws_ecs_cluster.main.name }
output "api_service_name" { value = aws_ecs_service.api.name }
output "web_service_name" { value = aws_ecs_service.web.name }
output "worker_service_name" { value = aws_ecs_service.worker.name }
output "migration_task_definition_arn" { value = aws_ecs_task_definition.migration.arn }
output "private_subnet_ids" { value = aws_subnet.private[*].id }
output "ecs_security_group_id" { value = aws_security_group.ecs.id }
output "artifact_bucket" { value = aws_s3_bucket.artifacts.id }
output "queue_urls" { value = { for key, queue in aws_sqs_queue.main : key => queue.url } }
output "cognito_user_pool_id" { value = aws_cognito_user_pool.main.id }
output "cognito_client_id" { value = aws_cognito_user_pool_client.web.id }
output "ecr_repository_urls" { value = { for key, repo in aws_ecr_repository.app : key => repo.repository_url } }
output "database_secret_arn" { value = aws_db_instance.main.master_user_secret[0].secret_arn
 sensitive = true }
