# ADR-0002 — PCI descope: the agent never touches a card

**Status:** Accepted · **Date:** 2026-06 · **Lead decision** (defend this first)

## Context

WillCall takes money over the phone. Under PCI DSS, **anything that can see or hear the
Primary Account Number (PAN) is in scope** — and there is no exemption for telephone
channels. For an AI voice agent, the moment a caller speaks a card number, the **LLM, the
transcript store, the model provider, and the logs** are all pulled into the cardholder
data environment (CDE). That is a catastrophic scope expansion and the single largest
breach surface in the system.

PCI DSS 4.0.1 (mandatory since 2025-03-31) raised the bar: MFA for all CDE access, stricter
segmentation, and a hard look at call recording. The old **"pause-and-resume" recording**
trick is effectively obsolete — it depends on a control an assessor must assume fails some
of the time, so it pulls the recording platform, storage, and QA tooling into scope anyway.

## Options

1. **Agent captures the card, with pause-and-resume recording.** Simplest conversationally;
   pulls the entire AI stack into the CDE; obsolete under 4.0.1. Rejected.
2. **Agent captures the card into a "secure" buffer it never logs.** Still in scope — the
   model still "hears" it. Rejected.
3. **Descope: the agent has no capture path at all.** At payment it transfers the caller to
   a channel-separated / DTMF capture path (delegated to a PCI-validated provider) and
   receives back only a **token**. The PAN never enters the agent's audio, transcript,
   network, or logs. **Chosen.**

## Decision

The agent **has no tool and no code path** that accepts a card field. `start_secure_payment`
*hands off* and returns a token; `payment/descoped_capture.py` accepts an order ref and
amount — never card digits — and actively raises `PanLeakError` if a PAN-like value is ever
passed in. The network (`infra/payment_segmentation.tf`) hard-denies any route from the
agent VPC to the capture VPC. The guarantee is proven mechanically by `eval/pan_scan.py`:
zero Luhn-valid card numbers in any transcript or log, including the adversarial scenario
where a caller reads a card number aloud.

## What we traded

A slightly less seamless payment moment (a deliberate handoff step) in exchange for keeping
the **entire AI stack out of the CDE**. This collapses the in-scope footprint from
**SAQ D (≈329 controls) to SAQ A (≈22 controls)** and removes the largest breach surface.

## When we'd revisit

If a provider offers a fully attested, in-band tokenization path that keeps the PAN out of
scope without the handoff — then the seam could move while preserving the descope.
