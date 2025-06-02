resource "aws_s3_bucket" "lambda" {
  bucket = "${local.workspace}-lambda"

  tags = {
    Name = local.workspace
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "lambda" {
  depends_on = [aws_s3_bucket_versioning.lambda]

  bucket = aws_s3_bucket.lambda.id

  rule {
    id = "remove-noncurrent"

    filter {}

    noncurrent_version_expiration {
      noncurrent_days           = 5
      newer_noncurrent_versions = 5
    }

    status = "Enabled"
  }
}

resource "aws_s3_bucket_versioning" "lambda" {
  bucket = aws_s3_bucket.lambda.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_object" "lambda" {
  bucket      = aws_s3_bucket.lambda.id
  key         = "lambda.zip"
  source      = "${path.module}/../lambda.zip"
  source_hash = filemd5("${path.module}/../lambda.zip")
}
