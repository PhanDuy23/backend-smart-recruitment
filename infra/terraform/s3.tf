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
