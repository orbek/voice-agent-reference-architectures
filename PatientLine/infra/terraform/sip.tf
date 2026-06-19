# SIP trunk (inbound only — v1 is inbound-only to sidestep TCPA, COMPLIANCE §4).
#
# PHI flows in the audio stream over this trunk, so the trunk provider MUST sign a BAA
# (the first of the "five BAAs", ADR-0008). Modeled as configuration; the concrete trunk
# is provisioned with a BAA-covered carrier and bound to LiveKit SIP.

resource "aws_ssm_parameter" "sip_config" {
  name        = "/${local.name_prefix}/sip/config"
  description = "Inbound SIP trunk configuration (BAA-covered carrier)."
  type        = "SecureString"
  key_id      = aws_kms_key.phi.key_id

  value = jsonencode({
    provider  = var.sip_trunk_provider
    direction = "inbound-only" # outbound would trigger TCPA (COMPLIANCE §4)
    # Inbound DID and trunk credentials are set out-of-band; non-PHI placeholders here.
    inbound_did = "<assigned-out-of-band>"
    baa_signed  = false # MUST be true before any real PHI call is accepted
  })

  tags = merge(var.tags, {
    Name        = "${local.name_prefix}-sip"
    phi-bearing = "true" # audio stream carries PHI
  })

  lifecycle {
    ignore_changes = [value]
  }
}

# Operational guardrail: in production, refuse to provision unless the trunk BAA is marked
# signed. (A real module would gate provisioning; here we surface the requirement.)
output "sip_requires_baa" {
  value = "Inbound SIP carries PHI in audio; the trunk BAA must be signed before accepting real calls (ADR-0008)."
}
