# LiveKit agent worker hosting (half-cascade pipeline, ADR-0001) in the agent VPC.
# Illustrative: an ECS service running the worker from agent/. No card data path here.

resource "aws_ecs_cluster" "agent" {
  name = "willcall-${var.environment}-agent"
  tags = var.tags
}

resource "aws_cloudwatch_log_group" "agent" {
  name              = "/willcall/${var.environment}/agent"
  retention_in_days = 30
  kms_key_id        = aws_kms_key.transcripts.arn
  tags              = var.tags
}

# Provider keys (LiveKit, STT/LLM/TTS) live in Secrets Manager, never in env files.
resource "aws_secretsmanager_secret" "provider_keys" {
  name        = "willcall-${var.environment}-provider-keys"
  description = "LiveKit + STT/LLM/TTS keys. MFA-gated access (PCI 4.0.1 for adjacent systems)."
  kms_key_id  = aws_kms_key.transcripts.arn
  tags        = var.tags
}

resource "aws_ecs_task_definition" "agent" {
  family                   = "willcall-agent"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "1024"
  memory                   = "2048"
  execution_role_arn       = aws_iam_role.agent_execution.arn
  container_definitions = jsonencode([{
    name      = "willcall-agent"
    image     = "willcall/agent:latest"
    essential = true
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.agent.name
        "awslogs-region"        = var.region
        "awslogs-stream-prefix" = "agent"
      }
    }
  }])
  tags = var.tags
}

resource "aws_iam_role" "agent_execution" {
  name = "willcall-${var.environment}-agent-exec"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "ecs-tasks.amazonaws.com" }
    }]
  })
  tags = var.tags
}
