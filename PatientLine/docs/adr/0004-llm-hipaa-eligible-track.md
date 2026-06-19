# ADR-0004 — LLM: HIPAA-eligible track

**Status:** Accepted

## Context

The reasoning/tool-calling LLM ingests prompts that contain PHI, so it is unambiguously a
business associate (ADR-0008). It must also be *reliable* at the bounded-decision logic: the
refill/scheduling boundary must never hallucinate an approval.

## Options

1. **Consumer LLM endpoint.** Most capable/cheapest, but no BAA and often trains on inputs —
   categorically disqualified for PHI.
2. **HIPAA-eligible LLM under a BAA with zero data retention.** A frontier **text** model
   offered on a compliant track.

## Decision

Route reasoning to a **HIPAA-eligible text LLM under a signed BAA with zero data retention**,
never a consumer endpoint. Use frontier *text* reasoning (ADR-0001) for reliable structured
tool-calling. Crucially, the LLM is **not** the safety boundary: the deterministic
`PolicyEngine` and the tools enforce the guardrails, and the model only selects among
policy-permitted actions (ADR-0007). The `config.py` `llm` slot is `zero_retention=True`.

## What we traded

Some of the flashiest/cheapest models and providers that won't sign a BAA, in exchange for a
lawful PHI path — and we deliberately do **not** rely on the model for safety, so a slightly
less capable compliant model is an acceptable trade.

## When we'd revisit

If a more capable model joined a compliant ZDR BAA track, we'd adopt it — but the in-code
guardrails stay regardless of model capability.
