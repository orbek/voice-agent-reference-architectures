# Encryption keys. Separate CMKs per data domain, least-privilege, rotation on.

resource "aws_kms_key" "transcripts" {
  description             = "WillCall redacted-transcript encryption (no PAN, PII stripped)."
  deletion_window_in_days = 14
  enable_key_rotation     = true
  tags                    = merge(var.tags, { Name = "willcall-transcripts" })
}

resource "aws_kms_alias" "transcripts" {
  name          = "alias/willcall-transcripts"
  target_key_id = aws_kms_key.transcripts.key_id
}

resource "aws_kms_key" "events" {
  description             = "WillCall CallCompleted event-bus encryption."
  deletion_window_in_days = 14
  enable_key_rotation     = true
  tags                    = merge(var.tags, { Name = "willcall-events" })
}

resource "aws_kms_alias" "events" {
  name          = "alias/willcall-events"
  target_key_id = aws_kms_key.events.key_id
}
