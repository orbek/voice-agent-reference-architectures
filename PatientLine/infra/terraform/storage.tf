# Encrypted-at-rest store for PHI-redacted transcripts and call records, with a defined
# retention policy and access logging (COMPLIANCE §10; build-spec storage.tf).
#
# Note: even though transcripts are PHI-REDACTED before they land here (postcall/redact.py),
# the bucket is still treated as PHI-bearing and fully locked down — defense in depth.

resource "aws_s3_bucket" "transcripts" {
  bucket = "${local.name_prefix}-transcripts"

  tags = merge(var.tags, {
    Name        = "${local.name_prefix}-transcripts"
    phi-bearing = "true"
    contents    = "phi-redacted-transcripts-and-records"
  })
}

# Block all public access.
resource "aws_s3_bucket_public_access_block" "transcripts" {
  bucket                  = aws_s3_bucket.transcripts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Encrypt at rest with the customer-managed KMS key.
resource "aws_s3_bucket_server_side_encryption_configuration" "transcripts" {
  bucket = aws_s3_bucket.transcripts.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.phi.arn
    }
    bucket_key_enabled = true
  }
}

# Versioning (integrity / recoverability).
resource "aws_s3_bucket_versioning" "transcripts" {
  bucket = aws_s3_bucket.transcripts.id
  versioning_configuration {
    status = "Enabled"
  }
}

# Retention: expire redacted transcripts per the documented policy (minimize, §10).
resource "aws_s3_bucket_lifecycle_configuration" "transcripts" {
  bucket = aws_s3_bucket.transcripts.id

  rule {
    id     = "expire-redacted-transcripts"
    status = "Enabled"

    expiration {
      days = var.transcript_retention_days
    }

    noncurrent_version_expiration {
      noncurrent_days = 30
    }
  }
}

# Enforce TLS in transit on every request (transmission security).
data "aws_iam_policy_document" "transcripts_tls_only" {
  statement {
    sid       = "DenyInsecureTransport"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.transcripts.arn, "${aws_s3_bucket.transcripts.arn}/*"]

    principals {
      type        = "*"
      identifiers = ["*"]
    }

    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_s3_bucket_policy" "transcripts" {
  bucket = aws_s3_bucket.transcripts.id
  policy = data.aws_iam_policy_document.transcripts_tls_only.json
}

# Access logging to a separate, locked-down log bucket (audit control).
resource "aws_s3_bucket" "access_logs" {
  bucket = "${local.name_prefix}-access-logs"

  tags = merge(var.tags, {
    Name    = "${local.name_prefix}-access-logs"
    purpose = "s3-access-audit-logs"
  })
}

resource "aws_s3_bucket_public_access_block" "access_logs" {
  bucket                  = aws_s3_bucket.access_logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_logging" "transcripts" {
  bucket        = aws_s3_bucket.transcripts.id
  target_bucket = aws_s3_bucket.access_logs.id
  target_prefix = "transcripts-access/"
}
