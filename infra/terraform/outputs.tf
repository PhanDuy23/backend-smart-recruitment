output "rds_endpoint" {
  value = aws_db_instance.postgres.address
}

output "rds_port" {
  value = aws_db_instance.postgres.port
}

output "rds_database" {
  value = aws_db_instance.postgres.db_name
}

output "rds_username" {
  value = aws_db_instance.postgres.username
}

output "s3_bucket_name" {
  description = "Name of the private bucket for CV files"
  value       = aws_s3_bucket.cv_storage.id
}

output "s3_bucket_arn" {
  description = "Bucket ARN for configuring backend IAM permissions"
  value       = aws_s3_bucket.cv_storage.arn
}

output "s3_bucket_region" {
  description = "AWS region containing the CV bucket"
  value       = aws_s3_bucket.cv_storage.region
}

output "ecs_instance_profile_name" {
  description = "Instance profile to attach to the ECS EC2 container instance."
  value       = aws_iam_instance_profile.ecs_instance.name
}

output "ecs_task_execution_role_arn" {
  description = "Execution role ARN for the ECS task definition."
  value       = aws_iam_role.ecs_task_execution.arn
}

output "ecs_task_role_arn" {
  description = "Application role ARN for S3 access from the backend task."
  value       = aws_iam_role.ecs_task.arn
}

output "github_deploy_role_arn" {
  description = "IAM role ARN to configure as AWS_ROLE_ARN in GitHub Actions."
  value       = aws_iam_role.github_deploy.arn
}

output "ecr_repository_arn" {
  description = "ECR repository ARN expected by the GitHub Actions role."
  value       = aws_ecr_repository.backend.arn
}

output "ecr_repository_url" {
  description = "ECR image URL used by the backend build and deploy workflow."
  value       = aws_ecr_repository.backend.repository_url
}

output "ecs_cluster_name" {
  description = "ECS cluster name configured on the EC2 container instance."
  value       = try(aws_ecs_cluster.backend[0].name, null)
}

output "ecs_instance_id" {
  description = "EC2 container instance ID registered with ECS."
  value       = try(aws_instance.ecs_container_instance[0].id, null)
}

output "ecs_instance_public_ip" {
  description = "Public IPv4 address, if enabled, for the ECS EC2 host."
  value       = try(aws_instance.ecs_container_instance[0].public_ip, null)
}

output "frontend_s3_bucket_name" {
  description = "Private S3 bucket to which the frontend workflow uploads dist/."
  value       = try(aws_s3_bucket.frontend[0].id, null)
}

output "frontend_cloudfront_distribution_id" {
  description = "CloudFront distribution ID for frontend deployment invalidations."
  value       = try(aws_cloudfront_distribution.frontend[0].id, null)
}

output "frontend_cloudfront_domain_name" {
  description = "HTTPS CloudFront domain; use as VITE_APP_API_URL without /api/v1."
  value       = try("https://${aws_cloudfront_distribution.frontend[0].domain_name}", null)
}

output "github_frontend_deploy_role_arn" {
  description = "IAM role ARN to configure as AWS_ROLE_ARN in frontend repository Actions secrets."
  value       = try(aws_iam_role.github_frontend_deploy[0].arn, null)
}
