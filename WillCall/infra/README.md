# infra/ — IaC and the segmentation evidence

Illustrative Terraform that encodes the architecture's network truth. The bar here is
`terraform validate`-clean and *readable as evidence* — **not** `apply` against a real
account (that needs a QSA and a real compliance program; the data here is synthetic).

## The scope diagram: what's in the CDE vs out

```
┌───────────────────────────── AGENT VPC (PCI scope: OUT) ─────────────────────────────┐
│  LiveKit worker (half-cascade)   STT / LLM / TTS egress                                │
│  redacted transcript store (S3, KMS)   logs (no PAN, no PII)   CallCompleted bus       │
│                                                                                        │
│   NO route ─────────────────────────────────────────────────────────────┐            │
└───────────────────────────────────────────────────────────────────────── │ ──────────┘
                                                                             │ (token callback only,
                                                                             │  one-way, audited)
┌──────────────────── PAYMENT VPC (capture — delegated to a validated provider) ─────────┐
│  isolated subnet · route table has ONLY a local route · NACL hard-denies the agent CIDR │
│  capture service SG: no ingress from the agent VPC                                       │
│  → the PAN lives only here (in a real deploy, only at the provider) and never crosses    │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

The descope (ADR-0002) is what shrinks the in-scope footprint from **SAQ D (≈329 controls)**
to **SAQ A (≈22 controls)**.

## Files

| File | What it shows |
|---|---|
| `main.tf` | Two sibling VPCs: `agent` (pci_scope=out) and `payment` (delegated capture). |
| `payment_segmentation.tf` | **The evidence.** No peering, isolated route table, SG + NACL that hard-deny the agent CIDR. |
| `livekit.tf` | Agent worker hosting (ECS/Fargate), encrypted logs, provider keys in Secrets Manager. |
| `sip.tf` | Inbound SIP trunk; recordings exclude the payment leg by design. |
| `events.tf` | `CallCompleted` event bus + least-privilege post-call processor (the deployed `postcall/`). |
| `storage.tf` | Encrypted, versioned, lifecycle-bounded buckets for **redacted** transcripts; audit logs. |
| `kms.tf` | Per-domain CMKs with rotation. |
| `variables.tf` | CIDRs, retention, tags (`data = synthetic-only`). |

## Validate locally

```bash
cd infra/terraform
terraform init -backend=false
terraform validate
```

> No real provider, SIP trunk, or cloud account is wired here. Do not `apply` this against
> a real environment without a QSA and legal review.
