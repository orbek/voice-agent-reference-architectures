# PatientLine — root module.
#
# Topology (build-spec §2): LiveKit + SIP (realtime media) -> CallCompleted event bus ->
# post-call workers -> encrypted transcript/record store, all under a customer-managed KMS
# key with full audit logging. Every PHI-bearing resource is tagged `phi-bearing = "true"`
# so the BAA scope is auditable from the infrastructure itself (infra/README.md).
#
# Build to the *proposed* 2025 Security Rule bar on purpose (COMPLIANCE §1.3): encryption
# everywhere, MFA, least privilege, audited policies.

terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }

  # Reference only. A real deployment uses an encrypted, access-logged remote state
  # backend (itself a control). Left commented so `plan` doesn't require a backend.
  # backend "s3" {
  #   bucket  = "patientline-tfstate"
  #   key     = "patientline/terraform.tfstate"
  #   region  = "us-east-1"
  #   encrypt = true
  # }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = var.tags
  }
}

locals {
  name_prefix = "${var.project}-${var.environment}"

  # Guardrail: refuse to label data as PHI outside a real, in-scope environment.
  is_production = var.environment == "production"
}

data "aws_caller_identity" "current" {}

output "name_prefix" {
  value = local.name_prefix
}

output "phi_dataflow_summary" {
  description = "Where PHI flows and which control/BAA covers each hop (see infra/README.md)."
  value = {
    telephony  = var.sip_trunk_provider
    platform   = var.livekit_url
    event_bus  = aws_cloudwatch_event_bus.call_completed.name
    store      = aws_s3_bucket.transcripts.bucket
    kms_key    = aws_kms_key.phi.arn
    audit_logs = aws_cloudwatch_log_group.audit.name
  }
}
