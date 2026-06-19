# PatientLine infrastructure variables.
#
# This Terraform is a REFERENCE topology and compliance evidence (build-spec §2, §3.1).
# It models the PHI-bearing resources and how they map to BAA scope. It is not wired to a
# real account and must not be applied against real PHI without a genuine compliance
# program, signed BAAs, and legal review (COMPLIANCE.md).

variable "project" {
  description = "Project/name prefix for tagged resources."
  type        = string
  default     = "patientline"
}

variable "environment" {
  description = "Deployment environment (synthetic | staging | production)."
  type        = string
  default     = "synthetic"

  validation {
    condition     = contains(["synthetic", "staging", "production"], var.environment)
    error_message = "environment must be one of: synthetic, staging, production."
  }
}

variable "aws_region" {
  description = "Region. MUST be a region whose BAA covers the services used (data residency, ADR-0008)."
  type        = string
  default     = "us-east-1"
}

variable "transcript_retention_days" {
  description = "Retention for PHI-redacted transcripts. Minimize per COMPLIANCE §10."
  type        = number
  default     = 365
}

variable "audit_log_retention_days" {
  description = "Retention for audit logs (PHI access trail). Kept longer than transcripts."
  type        = number
  default     = 2557 # ~7 years, a common healthcare audit retention
}

variable "kms_deletion_window_days" {
  description = "KMS key deletion window."
  type        = number
  default     = 30
}

variable "enable_mfa_enforcement" {
  description = "Enforce MFA on roles touching ePHI (Security Rule modernization, COMPLIANCE §1.3)."
  type        = bool
  default     = true
}

# --- LiveKit / SIP (modeled via variables; bound to a BAA-covered platform/trunk) ------
variable "livekit_url" {
  description = "LiveKit server/SIP endpoint. Self-hosted or a BAA-covered platform (ADR-0002)."
  type        = string
  default     = "wss://livekit.internal.example" # placeholder; non-PHI
}

variable "sip_trunk_provider" {
  description = "SIP trunk provider — must sign a BAA; PHI flows in the audio (ADR-0008)."
  type        = string
  default     = "<baa-eligible-sip-trunk>"
}

variable "tags" {
  description = "Base tags applied to all resources."
  type        = map(string)
  default = {
    project     = "patientline"
    data-class  = "synthetic" # flip to phi only behind a real compliance program
    managed-by  = "terraform"
    disclaimer  = "reference-architecture-synthetic-data-only"
  }
}
