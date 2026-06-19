# ADR-0001 — Half-cascade vs. full speech-to-speech

**Status:** Accepted · **Date:** 2026-06

## Context

LiveKit Agents supports both a full speech-to-speech (S2S) model and a "half-cascade"
pipeline (native-audio STT in → a text LLM for reasoning/tool-calling → dedicated TTS out).
WillCall handles money, regulated price representations, and a fraud surface — so
observability and reliable tool-calling matter more than the last few milliseconds of
naturalness.

## Options

1. **Full S2S.** Most natural latency and prosody; but a black box — harder to guarantee the
   PAN never lands somewhere it shouldn't, harder to log a clean (redacted) transcript, and
   tool-calling reliability is weaker for a high-stakes transactional flow.
2. **Half-cascade.** A text LLM in the middle gives reliable structured tool-calling, a
   loggable (redactable) transcript, and the freedom to route each layer (STT/LLM/TTS) to a
   vendor with the right data terms. **Chosen.**

## Decision

Half-cascade. The text LLM reasons and calls tools; the transcript is observable and can be
redacted (`redaction.py`) before any storage. This directly supports ADR-0002 (proving the
PAN never enters the transcript) and ADR-0008 (routing each layer to an appropriately
contracted vendor).

## What we traded

A small amount of conversational latency and prosodic naturalness versus S2S, in exchange
for observability, reliable tool-calling, and per-layer data-handling control. See
`docs/latency-budget.md` — we stay in the ~700 ms–1.2 s band.

## When we'd revisit

If an S2S model offered structured tool-calling and a verifiable, redactable transcript with
acceptable data terms, the naturalness gain could justify revisiting.
