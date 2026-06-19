# Encrypted storage for REDACTED transcripts + order records. NO cardholder data, ever.

resource "aws_s3_bucket" "transcripts" {
  bucket = "willcall-${var.environment}-transcripts"
  tags   = merge(var.tags, { Name = "willcall-transcripts", contains = "redacted-only" })
}

resource "aws_s3_bucket_public_access_block" "transcripts" {
  bucket                  = aws_s3_bucket.transcripts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "transcripts" {
  bucket = aws_s3_bucket.transcripts.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.transcripts.arn
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_versioning" "transcripts" {
  bucket = aws_s3_bucket.transcripts.id
  versioning_configuration {
    status = "Enabled"
  }
}

# Retention: redacted transcripts age out; nothing card-related is ever stored.
resource "aws_s3_bucket_lifecycle_configuration" "transcripts" {
  bucket = aws_s3_bucket.transcripts.id
  rule {
    id     = "expire-redacted-transcripts"
    status = "Enabled"
    filter {}
    expiration {
      days = var.transcript_retention_days
    }
  }
}

# Audit logging for the storage layer (COMPLIANCE §10).
resource "aws_s3_bucket" "audit_logs" {
  bucket = "willcall-${var.environment}-audit-logs"
  tags   = merge(var.tags, { Name = "willcall-audit-logs" })
}

resource "aws_s3_bucket_public_access_block" "audit_logs" {
  bucket                  = aws_s3_bucket.audit_logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
