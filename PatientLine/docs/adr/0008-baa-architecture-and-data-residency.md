# ADR-0008 — BAA architecture & data residency

**Status:** Accepted · **Lead ADR** (constrains all others)

## Context

A patient-access voice agent is legally a chain of **business associates**, each handling
PHI. Under HIPAA, a covered entity must have a **BAA** with every business associate that
creates, receives, maintains, or transmits PHI on its behalf, and the obligation **flows
down to subcontractors** (45 CFR §164.502(e), §164.308(b)). Critically, a signed BAA only
covers the **services declared in scope** — using an out-of-scope service for PHI is a
breach *even with a BAA in place* (COMPLIANCE §1.2). The architecture is downstream of this
rule, not the other way around.

## Options

1. **Managed, all-in-one voice platform.** One vendor, fastest launch. But it adds a fifth
   BAA *and* you must still prove it doesn't persist PHI on its endpoints; bringing your own
   compliant keys does not, by itself, make the platform compliant.
2. **Own each PHI hop (framework + per-layer BAAs).** Map telephony, STT, LLM, TTS, and the
   platform each to a BAA-covered, in-scope endpoint you control or directly contract.

## Decision

Adopt the **five-BAA architecture**: enumerate every PHI hop and bind each to a
BAA-covered, in-scope endpoint, with **zero data retention** on STT and LLM. Make this
explicit in two places:

- **Runtime:** `agent/patientline/config.py` declares each hop as a `ProviderSlot` with
  `requires_baa`/`baa_covered`/`in_scope_service`/`zero_retention`, and refuses to start in
  `mode=production` unless every PHI hop is BAA-covered and in-scope.
- **Infrastructure:** `infra/` tags every PHI-bearing resource `phi-bearing=true`, encrypts
  with a customer-managed KMS key, and pins **region = data residency**.

## What we traded

Vendor convenience and some of the flashiest models, in exchange for a lawful, auditable
PHI path where we can name the BAA covering every hop.

## When we'd revisit

If a managed platform offered a single BAA that *explicitly* covered every sub-service in
scope with contractual zero-retention and we could audit non-persistence — then below a
modest call volume the managed path's speed-to-launch could win.
