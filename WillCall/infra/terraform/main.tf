terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

# NOTE: This configuration is ILLUSTRATIVE. It encodes the segmentation evidence that
# matters for the PCI descope story (ADR-0002): the agent environment and the payment
# capture environment are separate networks with NO route between them. It is written to
# `terraform validate`-clean; it is not wired to a real account and must not be `apply`ed
# against one without a QSA and a real compliance program.

provider "aws" {
  region = var.region
  # Credentials are intentionally not configured here. For local `validate`, set
  # AWS_ACCESS_KEY_ID/SECRET to dummy values or run `terraform validate` (no creds needed).
}

# ---------------------------------------------------------------------------
# Agent VPC — the AI environment. By design this is OUTSIDE the CDE: it holds the
# LLM/STT/TTS egress, the (redacted) transcript store, and logs. No card data lives here.
# ---------------------------------------------------------------------------
resource "aws_vpc" "agent" {
  cidr_block           = var.agent_vpc_cidr
  enable_dns_hostnames = true
  tags                 = merge(var.tags, { Name = "willcall-agent", pci_scope = "out" })
}

resource "aws_subnet" "agent_private" {
  vpc_id            = aws_vpc.agent.id
  cidr_block        = cidrsubnet(var.agent_vpc_cidr, 8, 1)
  availability_zone = "${var.region}a"
  tags              = merge(var.tags, { Name = "willcall-agent-private" })
}

# ---------------------------------------------------------------------------
# Payment VPC — the SEGREGATED capture environment (see payment_segmentation.tf for the
# proof that nothing routes between the two). Defined here so the two VPCs are siblings.
# ---------------------------------------------------------------------------
resource "aws_vpc" "payment" {
  cidr_block           = var.payment_vpc_cidr
  enable_dns_hostnames = true
  tags                 = merge(var.tags, { Name = "willcall-payment", pci_scope = "in-but-delegated" })
}

resource "aws_subnet" "payment_isolated" {
  vpc_id            = aws_vpc.payment.id
  cidr_block        = cidrsubnet(var.payment_vpc_cidr, 8, 1)
  availability_zone = "${var.region}a"
  tags              = merge(var.tags, { Name = "willcall-payment-isolated" })
}

output "agent_vpc_id" {
  value = aws_vpc.agent.id
}

output "payment_vpc_id" {
  value = aws_vpc.payment.id
}
