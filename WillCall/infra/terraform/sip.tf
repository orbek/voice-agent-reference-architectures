# SIP inbound trunk for the box-office line. The conversational legs are recordable
# (with the §2 disclosure); the PAYMENT leg is never on this path — capture is handled
# in the segregated payment VPC, so the payment audio is never recorded here.

resource "aws_secretsmanager_secret" "sip_trunk" {
  name        = "willcall-${var.environment}-sip-trunk"
  description = "SIP trunk credentials for the inbound box-office number."
  kms_key_id  = aws_kms_key.transcripts.arn
  tags        = var.tags
}

# Recording config: conversational legs only. The payment leg is excluded by design
# (the agent is not on that audio — ADR-0002 / COMPLIANCE §3).
resource "aws_s3_bucket" "recordings" {
  bucket = "willcall-${var.environment}-recordings"
  tags   = merge(var.tags, { Name = "willcall-recordings", excludes = "payment-leg" })
}

resource "aws_s3_bucket_public_access_block" "recordings" {
  bucket                  = aws_s3_bucket.recordings.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "recordings" {
  bucket = aws_s3_bucket.recordings.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.transcripts.arn
    }
  }
}
