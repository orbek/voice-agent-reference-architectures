# CallCompleted event bus + post-call worker plumbing + audit logging.
#
# On hangup the realtime worker emits a `CallCompleted` event onto this bus; a rule routes
# it to the post-call worker (summarize -> FHIR write-back -> redact -> notify -> anomaly,
# see postcall/). The event payload references the call by id and carries NO raw PHI.

resource "aws_cloudwatch_event_bus" "call_completed" {
  name = "${local.name_prefix}-call-completed"

  tags = merge(var.tags, {
    Name = "${local.name_prefix}-call-completed"
    note = "event payloads are PHI-free; reference call by id"
  })
}

resource "aws_cloudwatch_event_rule" "call_completed" {
  name           = "${local.name_prefix}-call-completed"
  event_bus_name = aws_cloudwatch_event_bus.call_completed.name
  description    = "Route CallCompleted events to the post-call worker."

  event_pattern = jsonencode({
    "detail-type" : ["CallCompleted"],
    "source" : ["patientline.agent"]
  })
}

resource "aws_cloudwatch_event_target" "postcall" {
  rule           = aws_cloudwatch_event_rule.call_completed.name
  event_bus_name = aws_cloudwatch_event_bus.call_completed.name
  target_id      = "postcall-worker"
  arn            = aws_lambda_function.postcall_worker.arn
}

# Post-call worker (the postcall/ pipeline). Packaged separately; placeholder filename.
resource "aws_lambda_function" "postcall_worker" {
  function_name = "${local.name_prefix}-postcall-worker"
  role          = aws_iam_role.postcall_worker.arn
  runtime       = "python3.11"
  handler       = "postcall.handler.handle"
  filename      = "${path.module}/build/postcall.zip" # built in CI; not committed
  timeout       = 120
  memory_size   = 512

  environment {
    variables = {
      PL_PRACTICE_NAME = "Lakeshore Medical Group"
      PL_STORAGE       = aws_s3_bucket.transcripts.bucket
      PL_KMS_KEY       = aws_kms_key.phi.arn
      PL_MODE          = var.environment
    }
  }

  tags = merge(var.tags, { phi-bearing = "true" })
}

resource "aws_lambda_permission" "allow_eventbridge" {
  statement_id  = "AllowExecutionFromEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.postcall_worker.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.call_completed.arn
}

# --- audit logging (Security Rule audit controls; COMPLIANCE §1.1, §10) ----------------
resource "aws_cloudwatch_log_group" "audit" {
  name              = "/${local.name_prefix}/audit"
  retention_in_days = var.audit_log_retention_days
  kms_key_id        = aws_kms_key.phi.arn

  tags = merge(var.tags, {
    Name = "${local.name_prefix}-audit"
    note = "every PHI access logged; logs contain no raw PHI (telemetry.py)"
  })
}

# CloudTrail for management + data events on the PHI store (who accessed what, when).
resource "aws_cloudtrail" "audit" {
  name                          = "${local.name_prefix}-trail"
  s3_bucket_name                = aws_s3_bucket.access_logs.id
  include_global_service_events = true
  is_multi_region_trail         = true
  enable_log_file_validation    = true
  kms_key_id                    = aws_kms_key.phi.arn

  event_selector {
    read_write_type           = "All"
    include_management_events = true

    data_resource {
      type   = "AWS::S3::Object"
      values = ["${aws_s3_bucket.transcripts.arn}/"]
    }
  }

  tags = var.tags
}

# --- least-privilege role for the post-call worker -------------------------------------
data "aws_iam_policy_document" "postcall_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "postcall_worker" {
  name               = "${local.name_prefix}-postcall-worker"
  assume_role_policy = data.aws_iam_policy_document.postcall_assume.json
  tags               = var.tags
}

data "aws_iam_policy_document" "postcall_permissions" {
  statement {
    sid       = "WriteRedactedTranscripts"
    effect    = "Allow"
    actions   = ["s3:PutObject", "s3:GetObject"]
    resources = ["${aws_s3_bucket.transcripts.arn}/*"]
  }

  statement {
    sid       = "UsePhiKey"
    effect    = "Allow"
    actions   = ["kms:Encrypt", "kms:Decrypt", "kms:GenerateDataKey", "kms:DescribeKey"]
    resources = [aws_kms_key.phi.arn]
  }

  statement {
    sid       = "WriteAuditLogs"
    effect    = "Allow"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.audit.arn}:*"]
  }
}

resource "aws_iam_role_policy" "postcall_permissions" {
  name   = "${local.name_prefix}-postcall-permissions"
  role   = aws_iam_role.postcall_worker.id
  policy = data.aws_iam_policy_document.postcall_permissions.json
}
