data "aws_ssm_parameter" "ecs_optimized_ami" {
  count = var.enable_ecs_infrastructure ? 1 : 0
  name  = "/aws/service/ecs/optimized-ami/amazon-linux-2023/recommended/image_id"
}

data "aws_subnets" "default_vpc" {
  count = var.enable_ecs_infrastructure && var.ecs_subnet_id == null ? 1 : 0
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }

  filter {
    name   = "default-for-az"
    values = ["true"]
  }
}

locals {
  ecs_subnet_id = var.ecs_subnet_id != null ? var.ecs_subnet_id : (var.enable_ecs_infrastructure ? sort(data.aws_subnets.default_vpc[0].ids)[0] : null)
}

resource "aws_security_group" "ecs_instance" {
  count       = var.enable_ecs_infrastructure ? 1 : 0
  name        = "${var.project_name}-ecs-instance-sg"
  description = "Network access for the ECS EC2 container instance"
  vpc_id      = data.aws_vpc.default.id

  dynamic "ingress" {
    for_each = var.ecs_api_ingress_cidrs
    content {
      description = "Backend API from approved CIDR"
      from_port   = 8000
      to_port     = 8000
      protocol    = "tcp"
      cidr_blocks = [ingress.value]
    }
  }

  dynamic "ingress" {
    for_each = var.enable_frontend_infrastructure ? [data.aws_ec2_managed_prefix_list.cloudfront_origin_facing[0].id] : []
    content {
      description     = "Backend API from CloudFront origin-facing addresses"
      from_port       = var.frontend_backend_origin_http_port
      to_port         = var.frontend_backend_origin_http_port
      protocol        = "tcp"
      prefix_list_ids = [ingress.value]
    }
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name    = "${var.project_name}-ecs-instance-sg"
    Project = var.project_name
  }
}

resource "aws_iam_role_policy_attachment" "ecs_instance_ssm" {
  count      = var.enable_ecs_infrastructure ? 1 : 0
  role       = aws_iam_role.ecs_instance.name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_instance" "ecs_container_instance" {
  count                       = var.enable_ecs_infrastructure ? 1 : 0
  ami                         = data.aws_ssm_parameter.ecs_optimized_ami[0].value
  instance_type               = var.ecs_instance_type
  subnet_id                   = local.ecs_subnet_id
  vpc_security_group_ids      = [aws_security_group.ecs_instance[0].id]
  iam_instance_profile        = aws_iam_instance_profile.ecs_instance.name
  associate_public_ip_address = var.ecs_associate_public_ip
  key_name                    = var.ec2_key_pair_name

  user_data = <<-USER_DATA
    #!/bin/bash
    set -eu
    install -d -m 0755 /opt/models/SenOCR-Vi
    printf 'ECS_CLUSTER=%s\nECS_ENABLE_CONTAINER_METADATA=true\n' '${aws_ecs_cluster.backend[0].name}' > /etc/ecs/ecs.config
  USER_DATA

  user_data_replace_on_change = true

  root_block_device {
    volume_type           = "gp3"
    volume_size           = var.ecs_root_volume_size_gib
    encrypted             = true
    delete_on_termination = true
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  tags = {
    Name        = "${var.project_name}-ecs-ec2"
    Project     = var.project_name
    Environment = "production"
  }
}
