resource "aws_cloudfront_origin_access_control" "frontend" {
  count                             = var.enable_frontend_infrastructure ? 1 : 0
  name                              = "${var.project_name}-frontend-s3-oac"
  description                       = "Private access from CloudFront to the frontend S3 bucket"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_cloudfront_function" "frontend_spa_routing" {
  count   = var.enable_frontend_infrastructure ? 1 : 0
  name    = "${var.project_name}-frontend-spa-routing"
  runtime = "cloudfront-js-2.0"
  comment = "Serve the Vite SPA entry point for frontend routes"
  publish = true
  code    = <<-JS
    function handler(event) {
      var request = event.request;
      var uri = request.uri;
      if (uri === "/") return request;
      var lastSegment = uri.substring(uri.lastIndexOf("/") + 1);
      if (lastSegment.indexOf(".") === -1) request.uri = "/index.html";
      return request;
    }
  JS
}

resource "aws_cloudfront_distribution" "frontend" {
  count               = var.enable_frontend_infrastructure ? 1 : 0
  enabled             = true
  comment             = "${var.project_name} frontend and backend API"
  price_class         = "PriceClass_100"
  default_root_object = "index.html"

  origin {
    domain_name              = aws_s3_bucket.frontend[0].bucket_regional_domain_name
    origin_id                = "frontend-s3"
    origin_access_control_id = aws_cloudfront_origin_access_control.frontend[0].id
  }

  origin {
    domain_name = var.frontend_backend_origin_domain != null ? var.frontend_backend_origin_domain : (var.enable_ecs_infrastructure ? aws_instance.ecs_container_instance[0].public_dns : "")
    origin_id   = "backend-ec2-http"

    custom_origin_config {
      http_port              = var.frontend_backend_origin_http_port
      https_port             = 443
      origin_protocol_policy = "http-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }

  default_cache_behavior {
    target_origin_id       = "frontend-s3"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD", "OPTIONS"]
    cached_methods         = ["GET", "HEAD", "OPTIONS"]
    compress               = true
    function_association {
      event_type   = "viewer-request"
      function_arn = aws_cloudfront_function.frontend_spa_routing[0].arn
    }
    cache_policy_id = "658327ea-f89d-4fab-a63d-7e88639e58f6" # Managed-CachingOptimized
  }

  ordered_cache_behavior {
    path_pattern             = "/api/*"
    target_origin_id         = "backend-ec2-http"
    viewer_protocol_policy   = "redirect-to-https"
    allowed_methods          = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods           = ["GET", "HEAD", "OPTIONS"]
    compress                 = true
    cache_policy_id          = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad" # Managed-CachingDisabled
    origin_request_policy_id = "b689b0a8-53d0-40ab-baf2-68738e2966ac" # Managed-AllViewerExceptHostHeader
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }

  tags = {
    Project = var.project_name
  }
}

resource "aws_s3_bucket_policy" "frontend_cloudfront" {
  count  = var.enable_frontend_infrastructure ? 1 : 0
  bucket = aws_s3_bucket.frontend[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "AllowCloudFrontReadOnly"
      Effect    = "Allow"
      Principal = { Service = "cloudfront.amazonaws.com" }
      Action    = "s3:GetObject"
      Resource  = "${aws_s3_bucket.frontend[0].arn}/*"
      Condition = { StringEquals = { "AWS:SourceArn" = aws_cloudfront_distribution.frontend[0].arn } }
    }]
  })
  depends_on = [aws_s3_bucket_public_access_block.frontend]
}

