# ===========================================================================
# THE SEGMENTATION EVIDENCE (ADR-0002).
#
# This file is the network proof behind the PCI descope: the agent VPC and the payment
# capture VPC are NOT peered, share NO route, and the payment subnet's security group
# denies all ingress from the agent CIDR. The agent literally cannot reach the capture
# path over the network; it only ever receives a token back via a separate, audited
# server-to-server callback (modeled as a one-way event in events.tf).
# ===========================================================================

# Deliberately NO aws_vpc_peering_connection between agent and payment. (Its absence is
# the point — do not add one.)

# The payment subnet is fully isolated: its route table has only a local route.
resource "aws_route_table" "payment_isolated" {
  vpc_id = aws_vpc.payment.id
  tags   = merge(var.tags, { Name = "willcall-payment-isolated-rt" })
  # No 0.0.0.0/0, no peering route, no route toward the agent VPC CIDR.
}

resource "aws_route_table_association" "payment_isolated" {
  subnet_id      = aws_subnet.payment_isolated.id
  route_table_id = aws_route_table.payment_isolated.id
}

# Security group on the capture service: deny everything from the agent network.
resource "aws_security_group" "payment_capture" {
  name        = "willcall-payment-capture"
  description = "Capture service SG — no ingress from the agent VPC; the agent cannot reach it."
  vpc_id      = aws_vpc.payment.id
  tags        = merge(var.tags, { Name = "willcall-payment-capture", pci = "delegated-capture" })

  # Ingress only from the PCI-validated provider's published ranges (placeholder).
  ingress {
    description = "Inbound DTMF/capture from the validated provider only"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["198.51.100.0/24"] # RFC5737 doc range — replace with provider's AOC'd ranges
  }

  # Explicitly NOT allowing the agent VPC CIDR.
  egress {
    description = "Token callback egress to the event bus endpoint only"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["203.0.113.0/24"] # RFC5737 doc range — event-bus ingest endpoint
  }
}

# A network ACL that additionally denies the agent CIDR at the subnet edge (defense in depth).
resource "aws_network_acl" "payment_isolated" {
  vpc_id     = aws_vpc.payment.id
  subnet_ids = [aws_subnet.payment_isolated.id]
  tags       = merge(var.tags, { Name = "willcall-payment-nacl" })

  ingress {
    rule_no    = 90
    action     = "deny"
    protocol   = "-1"
    from_port  = 0
    to_port    = 0
    cidr_block = var.agent_vpc_cidr # hard deny: agent network -> payment subnet
  }

  ingress {
    rule_no    = 100
    action     = "allow"
    protocol   = "tcp"
    from_port  = 443
    to_port    = 443
    cidr_block = "198.51.100.0/24"
  }

  egress {
    rule_no    = 100
    action     = "allow"
    protocol   = "tcp"
    from_port  = 443
    to_port    = 443
    cidr_block = "203.0.113.0/24"
  }
}
