# `infra/` — Infrastructure as Code (and compliance evidence)

This Terraform is a **reference topology** that doubles as compliance evidence
(build-spec §2, §3.1). It models the PHI-bearing resources and shows how each maps to BAA
scope and to a control. It is **not wired to a real account** and must not be applied
against real PHI without a genuine compliance program, signed BAAs, and legal review
(see `COMPLIANCE.md`).

> Synthetic data only. The `tags.data-class` default is `synthetic`.

## Topology

```
Caller ─SIP(inbound-only)─▶ LiveKit platform ─▶ CallCompleted event bus ─▶ post-call worker
                                                                              │
                                       encrypted transcript/record store ◀────┘
                                       (KMS-encrypted, retention, access-logged)
        all PHI access ─▶ audit logs + CloudTrail (KMS-encrypted, ~7yr retention)
```

## Files

| File | Resources | PHI-bearing? |
|---|---|---|
| `main.tf` | providers, tags, `phi_dataflow_summary` output | — |
| `variables.tf` | inputs incl. retention + region (data residency) | — |
| `kms.tf` | customer-managed key for all ePHI; rotation; least-privilege key policy | key protects PHI |
| `storage.tf` | S3 transcript store: KMS-encrypted, versioned, TLS-only, retention, access-logged | ✅ |
| `events.tf` | CallCompleted EventBridge bus + rule, post-call worker (Lambda), least-priv role, audit log group, CloudTrail | ✅ |
| `livekit.tf` | platform/provider secrets in Secrets Manager (KMS-encrypted) | keys → PHI media |
| `sip.tf` | inbound-only SIP trunk config (SSM SecureString) | ✅ (audio carries PHI) |

## The five-BAA problem, in the infrastructure

Every PHI hop must land on a BAA-covered, **in-scope** endpoint (ADR-0008, COMPLIANCE
§1.2). The infra makes the hops explicit:

1. **Telephony (SIP trunk)** — `sip.tf`; `baa_signed` must be `true` before accepting real calls.
2. **Platform (LiveKit)** — `livekit.tf`; self-hosted/owned (ADR-0002) so we don't add a fifth BAA behind a black box.
3. **STT / LLM / TTS** — provider keys in `livekit.tf`'s secret; each must be a BAA-eligible, in-scope, zero-retention endpoint (`config.py` enforces the same at runtime).
4. **Storage** — `storage.tf`; KMS-encrypted even though transcripts are already PHI-redacted (defense in depth).

Resources that touch PHI are tagged `phi-bearing = "true"` so the BAA scope is auditable
straight from the infrastructure.

## Built to the proposed 2025 Security Rule bar (on purpose)

Per `COMPLIANCE.md` §1.3, this models the stricter anticipated standard: encryption at
rest (KMS) **and** in transit (TLS-only bucket policy), MFA enforcement
(`enable_mfa_enforcement`), least-privilege IAM, log-file validation, and audited
retention. Good engineering regardless, and it future-proofs the artifact.

## Why you can't `terraform apply` this here

There are no real credentials and several values are out-of-band placeholders
(`<set-out-of-band>`). The point is the **design and the evidence**, not a live stack.
`terraform fmt` / `validate` require provider plugins (`terraform init`); run those in an
environment with network access if you want to lint the HCL.
