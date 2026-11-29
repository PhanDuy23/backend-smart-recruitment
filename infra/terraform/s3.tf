resource "aws_s3_bucket" "cv_storage" {
  bucket        = var.s3_bucket_name
  bucket_prefix = var.s3_bucket_name == null ? "${var.project_name}-cv-" : null
}

resource "aws_s3_bucket_public_access_block" "cv_storage" {
  bucket = aws_s3_bucket.cv_storage.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket" "frontend" {
  count         = var.enable_frontend_infrastructure ? 1 : 0
  bucket        = local.frontend_bucket_name
  bucket_prefix = local.frontend_bucket_name == null ? "${var.project_name}-frontend-" : null

  tags = {
    Name    = "${var.project_name}-frontend"
    Project = var.project_name
  }
}

resource "aws_s3_bucket_public_access_block" "frontend" {
  count  = var.enable_frontend_infrastructure ? 1 : 0
  bucket = aws_s3_bucket.frontend[0].id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}


