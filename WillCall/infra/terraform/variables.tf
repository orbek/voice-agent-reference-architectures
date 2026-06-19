variable "region" {
  description = "Cloud region for all WillCall resources."
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Deployment environment name."
  type        = string
  default     = "dev"
}

variable "agent_vpc_cidr" {
  description = "CIDR for the agent VPC (LLM/STT/TTS, transcript store, logs). NOT in PCI scope."
  type        = string
  default     = "10.10.0.0/16"
}

variable "payment_vpc_cidr" {
  description = "CIDR for the SEGREGATED payment capture VPC. There is no route from the agent VPC."
  type        = string
  default     = "10.20.0.0/16"
}

variable "transcript_retention_days" {
  description = "Retention for redacted transcripts (PII stripped, no PAN ever)."
  type        = number
  default     = 90
}

variable "tags" {
  description = "Common tags."
  type        = map(string)
  default = {
    project = "willcall"
    data    = "synthetic-only"
    note    = "no-real-cardholder-data"
  }
}
