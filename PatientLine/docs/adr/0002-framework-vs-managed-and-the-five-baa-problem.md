# ADR-0002 — Framework vs. managed platform

**Status:** Accepted

## Context

We can build on an agent **framework** (LiveKit Agents) where we own each component and its
BAA, or on a **managed voice-agent platform** that bundles telephony + STT + LLM + TTS.
This interacts directly with the five-BAA problem (ADR-0008).

## Options

1. **Managed platform.** Fastest to launch; one integration. But it adds a *fifth* BAA, and
   you must still prove the platform does not persist PHI on its endpoints. Bringing your own
   keys does not make the platform itself compliant.
2. **Framework (LiveKit Agents).** You own each PHI hop and contract each BAA directly; the
   platform layer is self-hosted/owned, so it isn't an additional opaque BAA.

## Decision

Build on the **framework**. Owning each hop lets us bind every PHI boundary to a
BAA-covered, in-scope endpoint we can audit, and keeps the platform layer under our control
rather than behind a black box (reinforces ADR-0001 and ADR-0008).

## What we traded

Speed-to-launch below modest call volume, and more integration/operational work (we wire
SIP, STT, LLM, TTS ourselves — see `agent/patientline/session.py` and `infra/`).

## When we'd revisit

Above a volume where the operational burden dominates, *and* given a managed platform whose
single BAA explicitly covers every in-scope sub-service with auditable non-persistence, the
managed path could become the better trade.
