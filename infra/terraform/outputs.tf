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
