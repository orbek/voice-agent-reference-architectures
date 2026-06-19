# Customer-managed KMS key for all ePHI at rest, with key-usage audit logging.
# Encryption at rest is required (Security Rule; built to the proposed-2025 bar, §1.3).

resource "aws_kms_key" "phi" {
  description             = "${local.name_prefix} ePHI encryption key (transcripts, records, events)"
  deletion_window_in_days = var.kms_deletion_window_days
  enable_key_rotation     = true # annual rotation

  tags = merge(var.tags, {
    Name         = "${local.name_prefix}-phi-kms"
    phi-bearing  = "true"
    purpose      = "encrypt-ephi-at-rest"
  })
}

resource "aws_kms_alias" "phi" {
  name          = "alias/${local.name_prefix}-phi"
  target_key_id = aws_kms_key.phi.key_id
}

# Least-privilege key policy: only the account root (for admin) and the post-call worker
# role may use the key; all use is logged via CloudTrail (audit.tf-style, see events.tf).
data "aws_iam_policy_document" "phi_kms" {
  statement {
    sid       = "EnableRootAccountAdmin"
    effect    = "Allow"
    actions   = ["kms:*"]
    resources = ["*"]

    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${data.aws_caller_identity.current.account_id}:root"]
    }
  }

  statement {
    sid    = "AllowPostCallWorkerUse"
    effect = "Allow"
    actions = [
      "kms:Encrypt",
      "kms:Decrypt",
      "kms:GenerateDataKey",
      "kms:DescribeKey",
    ]
    resources = ["*"]

    principals {
      type        = "AWS"
      identifiers = [aws_iam_role.postcall_worker.arn]
    }
  }
}

resource "aws_kms_key_policy" "phi" {
  key_id = aws_kms_key.phi.id
  policy = data.aws_iam_policy_document.phi_kms.json
}
