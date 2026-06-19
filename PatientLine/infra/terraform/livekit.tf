# LiveKit platform (ADR-0002: framework over managed platform).
#
# We own the realtime media platform so each PHI hop lands on a BAA-covered, in-scope
# endpoint we control, rather than adding a fifth BAA behind a managed black box. This is
# modeled here as configuration + a secrets reference; the actual server runs on
# self-hosted compute (or a BAA-covered platform) outside this minimal reference.

resource "aws_secretsmanager_secret" "livekit" {
  name        = "${local.name_prefix}-livekit"
  description = "LiveKit API key/secret + provider keys (BAA-eligible endpoints only)."
  kms_key_id  = aws_kms_key.phi.arn

  tags = merge(var.tags, {
    Name        = "${local.name_prefix}-livekit"
    phi-adjacent = "true" # keys grant access to PHI-bearing media
  })
}

# Placeholder version. Real values are injected out-of-band (never committed); for
# synthetic/local runs these are non-PHI test keys (README quickstart).
resource "aws_secretsmanager_secret_version" "livekit" {
  secret_id = aws_secretsmanager_secret.livekit.id
  secret_string = jsonencode({
    livekit_url    = var.livekit_url
    livekit_key    = "<set-out-of-band>"
    livekit_secret = "<set-out-of-band>"
    # Each provider slot MUST be a BAA-covered, in-scope endpoint (config.py / ADR-0008).
    stt_provider = "<baa-eligible-medical-stt>"
    llm_provider = "<baa-eligible-zdr-llm>"
    tts_provider = "<baa-eligible-tts>"
  })

  lifecycle {
    ignore_changes = [secret_string] # managed out-of-band after first apply
  }
}

output "livekit_secret_arn" {
  value = aws_secretsmanager_secret.livekit.arn
}
