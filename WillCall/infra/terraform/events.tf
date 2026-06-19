# CallCompleted event bus (ADR-0005). Post-call work runs off this, not on the call path.
# It also models the ONE-WAY token callback from the segregated capture environment.

resource "aws_cloudwatch_event_bus" "call_completed" {
  name = "willcall-${var.environment}-call-completed"
  tags = var.tags
}

# Rule: route CallCompleted events to the post-call processor.
resource "aws_cloudwatch_event_rule" "call_completed" {
  name           = "willcall-call-completed"
  event_bus_name = aws_cloudwatch_event_bus.call_completed.name
  description    = "Fires when a call hangs up; triggers summarize/redact/write/anomaly/notify."
  event_pattern = jsonencode({
    source      = ["willcall.agent"]
    detail-type = ["CallCompleted"]
  })
  tags = var.tags
}

resource "aws_cloudwatch_event_target" "postcall" {
  rule           = aws_cloudwatch_event_rule.call_completed.name
  event_bus_name = aws_cloudwatch_event_bus.call_completed.name
  target_id      = "postcall-processor"
  arn            = aws_lambda_function.postcall.arn
}

# The post-call processor (the deployed form of postcall/handler.py).
resource "aws_lambda_function" "postcall" {
  function_name = "willcall-${var.environment}-postcall"
  role          = aws_iam_role.postcall.arn
  runtime       = "python3.12"
  handler       = "handler.lambda_handler"
  filename      = "${path.module}/postcall_placeholder.zip"
  # source_code_hash intentionally omitted; this is illustrative IaC.
  timeout = 30
  environment {
    variables = {
      TRANSCRIPT_BUCKET = aws_s3_bucket.transcripts.bucket
    }
  }
  tags = var.tags
}

resource "aws_iam_role" "postcall" {
  name = "willcall-${var.environment}-postcall"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
  tags = var.tags
}

# Least-privilege: the processor may write only the redacted transcript bucket.
resource "aws_iam_role_policy" "postcall" {
  name = "willcall-postcall-policy"
  role = aws_iam_role.postcall.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:PutObject"]
      Resource = "${aws_s3_bucket.transcripts.arn}/*"
    }]
  })
}
