resource "aws_ecs_cluster" "backend" {
  count = var.enable_ecs_infrastructure ? 1 : 0

  name = "${var.project_name}-cluster"

  setting {
    name  = "containerInsights"
    value = "disabled"
  }

  tags = {
    Project     = var.project_name
    Environment = "production"
  }
}

resource "aws_ecs_task_definition" "backend" {
  count                    = var.enable_ecs_infrastructure ? 1 : 0
  family                   = "${var.project_name}-backend"
  requires_compatibilities = ["EC2"]
  network_mode             = "host"
  cpu                      = tostring(var.ecs_task_cpu)
  memory                   = tostring(var.ecs_task_memory_mib)
  execution_role_arn       = aws_iam_role.ecs_task_execution.arn
  task_role_arn            = aws_iam_role.ecs_task.arn

  volume {
    name      = "senocr-model"
    host_path = "/opt/models/SenOCR-Vi"
  }

  container_definitions = jsonencode([{
    name      = "backend"
    image     = "${aws_ecr_repository.backend.repository_url}:${var.backend_image_tag}"
    essential = true
    cpu       = var.ecs_task_cpu
    memory    = var.ecs_task_memory_mib

    portMappings = [{
      containerPort = 8000
      hostPort      = 8000
      protocol      = "tcp"
    }]

    mountPoints = [{
      sourceVolume  = "senocr-model"
      containerPath = "/opt/models/SenOCR-Vi"
      readOnly      = true
    }]

    environment = [
      { name = "SERVER__ENV", value = "prod" },
      { name = "SERVER__DEBUG", value = "false" },
      { name = "SERVER__PORT", value = "8000" },
      { name = "SERVER__ALLOWED_HOSTS", value = join(",", var.backend_allowed_hosts) },
      { name = "CORS__ALLOW_ORIGINS", value = join(",", var.frontend_cors_origins) },
      { name = "CORS__ALLOW_METHODS", value = "GET,POST,PUT,PATCH,DELETE,OPTIONS" },
      { name = "CORS__ALLOW_HEADERS", value = "Authorization,Content-Type,Accept-Language,X-Requested-With,X-Request-ID" },
      { name = "CORS__EXPOSE_HEADERS", value = "X-Request-ID" },
      { name = "S3__BUCKET", value = aws_s3_bucket.cv_storage.id },
      { name = "S3__REGION", value = var.aws_region },
      { name = "S3__PREFIX", value = "cv/email" },
      { name = "OCR__ENABLED", value = "true" },
      { name = "OCR__MODEL_DIR", value = "/opt/models/SenOCR-Vi" },
      { name = "LOG__ACCESS_LOG_EXCLUDED_PATH_PREFIXES", value = "openapi.json,docs,redoc,health,admin" },
    ]

    secrets = [
      { name = "DATABASE__URL", valueFrom = "${var.backend_secrets_arn}:DATABASE__URL::" },
      { name = "AUTH__SECRET_KEY", valueFrom = "${var.backend_secrets_arn}:AUTH__SECRET_KEY::" },
      { name = "EXTRACTION__API_KEY", valueFrom = "${var.backend_secrets_arn}:EXTRACTION__API_KEY::" },
      { name = "GMAIL__CLIENT_ID", valueFrom = "${var.backend_secrets_arn}:GMAIL__CLIENT_ID::" },
      { name = "GMAIL__CLIENT_SECRET", valueFrom = "${var.backend_secrets_arn}:GMAIL__CLIENT_SECRET::" },
      { name = "GMAIL__TOKEN_ENCRYPTION_KEY", valueFrom = "${var.backend_secrets_arn}:GMAIL__TOKEN_ENCRYPTION_KEY::" },
    ]

    healthCheck = {
      command = [
        "CMD-SHELL",
        "python -c \"import json,urllib.request; d=json.load(urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/',timeout=4)); raise SystemExit(0 if d.get('data',{}).get('healthy') else 1)\"",
      ]
      interval    = 30
      timeout     = 5
      retries     = 3
      startPeriod = 180
    }

  }])

  tags = {
    Project     = var.project_name
    Environment = "production"
  }
}

resource "aws_ecs_service" "backend" {
  count           = var.enable_ecs_infrastructure ? 1 : 0
  name            = "${var.project_name}-backend"
  cluster         = aws_ecs_cluster.backend[0].id
  task_definition = aws_ecs_task_definition.backend[0].arn
  desired_count   = var.ecs_service_desired_count
  launch_type     = "EC2"

  deployment_minimum_healthy_percent = 0
  deployment_maximum_percent         = 100

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  depends_on = [
    aws_iam_role_policy_attachment.ecs_task_execution,
  ]

  lifecycle {
    # GitHub Actions registers new task-definition revisions during deployments.
    ignore_changes = [task_definition, desired_count]
  }

  tags = {
    Project     = var.project_name
    Environment = "production"
  }
}
