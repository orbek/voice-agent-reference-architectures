# ADR-0005 — Post-call work is event-driven

**Status:** Accepted · **Date:** 2026-06

## Context

Summarization, order writing, PII redaction-for-storage, and anomaly scanning are not on the
conversational critical path. Doing them inline would add latency to every turn and couple
the live agent to slower downstream systems.

## Decision

When a call hangs up, the agent emits a **`CallCompleted`** event. A separate consumer
(`postcall/handler.py`, deployed as the Lambda in `infra/events.tf`) runs the pipeline:
**summarize → redact → write order → scan anomalies → notify**. Redaction runs **before**
anything is persisted, so no PII (and, by architecture, no PAN) is ever written.

## What we traded

Eventual-consistency for post-call artifacts (an order record appears seconds after hangup,
not during the call) in exchange for a fast conversational path and clean decoupling.

## When we'd revisit

If a downstream consumer needs sub-second order confirmation *during* the call, that
specific step could move inline — but redaction-before-persistence stays non-negotiable.
