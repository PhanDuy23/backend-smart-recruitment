variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "ap-southeast-1"
}

variable "project_name" {
  description = "Project name"
  type        = string
  default     = "smart-recruitment"
}

variable "ecr_repository_name" {
  description = "ECR repository name used by the backend image and GitHub Actions role."
  type        = string
  default     = "smart-recruitment-backend"
}

variable "github_repository" {
  description = "GitHub repository allowed to deploy, in owner/repository format."
  type        = string
  default     = "PhanDuy23/backend-smart-recruitment"

  validation {
    condition     = can(regex("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", var.github_repository))
    error_message = "github_repository must be in owner/repository format."
  }
}

variable "github_repository_owner_id" {
  description = "Immutable GitHub owner ID used in the GitHub Actions OIDC subject claim."
  type        = string
  default     = "150098046"
}

variable "github_repository_id" {
  description = "Immutable GitHub repository ID used in the GitHub Actions OIDC subject claim."
  type        = string
  default     = "1400322245"
}

variable "github_branch" {
  description = "Only this branch may assume the GitHub Actions deploy role."
  type        = string
  default     = "main"
}

variable "ecs_instance_type" {
  description = "EC2 instance type for the single ECS container host."
  type        = string
  default     = "t3.large"
}

variable "enable_ecs_infrastructure" {
  description = "Enable the ECS cluster, EC2 host, task definition, and service after the ECR image and application secret exist."
  type        = bool
  default     = false
}

variable "ecs_subnet_id" {
  description = "Optional subnet for the ECS EC2 host; defaults to the first default-VPC subnet."
  type        = string
  default     = null
  nullable    = true
}

variable "ecs_associate_public_ip" {
  description = "Assign a public IPv4 address to the ECS host."
  type        = bool
  default     = true
}

variable "ecs_api_ingress_cidrs" {
  description = "CIDRs allowed to reach port 8000 directly; empty keeps the backend private until ingress is configured."
  type        = list(string)
  default     = []
}

variable "ec2_key_pair_name" {
  description = "Optional existing EC2 key pair. Prefer Session Manager when practical."
  type        = string
  default     = null
  nullable    = true
}

variable "ecs_root_volume_size_gib" {
  description = "Encrypted root volume size for Docker layers and runtime files."
  type        = number
  default     = 50

  validation {
    condition     = var.ecs_root_volume_size_gib >= 30
    error_message = "The ECS EC2 root volume must be at least 30 GiB."
  }
}

variable "backend_secrets_arn" {
  description = "Secrets Manager secret ARN containing JSON keys DATABASE__URL, AUTH__SECRET_KEY, EXTRACTION__API_KEY, GMAIL__CLIENT_ID, GMAIL__CLIENT_SECRET, and GMAIL__TOKEN_ENCRYPTION_KEY."
  type        = string
  default     = null
  nullable    = true

  validation {
    condition     = !var.enable_ecs_infrastructure || (var.backend_secrets_arn != null && var.backend_secrets_arn != "")
    error_message = "Set backend_secrets_arn before enabling ECS infrastructure."
  }
}

variable "backend_image_tag" {
  description = "Existing ECR image tag used when Terraform first creates the ECS service; use a pushed Git SHA tag."
  type        = string
  default     = "bootstrap"

  validation {
    condition     = !var.enable_ecs_infrastructure || var.backend_image_tag != ""
    error_message = "Set backend_image_tag to an image already pushed to ECR before enabling ECS infrastructure."
  }
}

variable "backend_allowed_hosts" {
  description = "Allowed Host header values for the backend API."
  type        = list(string)
  default     = []

  validation {
    condition     = !var.enable_ecs_infrastructure || length(var.backend_allowed_hosts) > 0
    error_message = "Set at least one backend_allowed_hosts value before enabling ECS infrastructure."
  }
}

variable "frontend_cors_origins" {
  description = "Exact frontend origins allowed by backend CORS."
  type        = list(string)
  default     = []

  validation {
    condition     = !var.enable_ecs_infrastructure || length(var.frontend_cors_origins) > 0
    error_message = "Set at least one frontend_cors_origins value before enabling ECS infrastructure."
  }
}

variable "enable_frontend_infrastructure" {
  description = "Create the static frontend bucket, CloudFront distribution, and frontend GitHub Actions deploy role."
  type        = bool
  default     = false
}

variable "frontend_github_repository" {
  description = "Frontend GitHub repository allowed to deploy, in owner/repository format."
  type        = string
  default     = "PhanDuy23/frontend-smart-recruitment"
}

variable "frontend_github_repository_id" {
  description = "Immutable GitHub repository ID for the frontend OIDC trust policy. Set this before enabling frontend infrastructure."
  type        = string
  default     = null
  nullable    = true
}

variable "frontend_github_branch" {
  description = "Frontend branch allowed to deploy through GitHub Actions OIDC."
  type        = string
  default     = "main"
}

variable "frontend_s3_bucket_name" {
  description = "Optional globally unique bucket name for the frontend build. If omitted, Terraform generates one with a project prefix."
  type        = string
  default     = null
  nullable    = true
}

variable "frontend_backend_origin_domain" {
  description = "Optional public DNS name for the existing backend EC2 instance. Defaults to the Terraform-managed ECS EC2 host."
  type        = string
  default     = null
  nullable    = true
}

variable "frontend_backend_origin_http_port" {
  description = "HTTP port exposed by the backend EC2 host to CloudFront."
  type        = number
  default     = 8000
}

variable "ecs_task_cpu" {
  description = "CPU units reserved for the backend task."
  type        = number
  default     = 2048
}

variable "ecs_task_memory_mib" {
  description = "Memory in MiB reserved for the backend task."
  type        = number
  default     = 6144
}

variable "ecs_service_desired_count" {
  description = "Number of backend tasks; one task is appropriate for the single EC2 host."
  type        = number
  default     = 1
}

variable "s3_bucket_name" {
  description = "Optional globally unique S3 bucket name. When null, Terraform generates a name using the project prefix."
  type        = string
  default     = null
}

variable "db_name" {
  description = "PostgreSQL database name"
  type        = string
}

variable "db_username" {
  description = "PostgreSQL master username"
  type        = string
}

variable "db_password" {
  description = "PostgreSQL master password"
  type        = string
  sensitive   = true
}
