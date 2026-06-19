# ADR-0008 — STT/LLM/TTS vendor & data handling

**Status:** Accepted · **Date:** 2026-06

## Context

The half-cascade (ADR-0001) lets us pick a different vendor for each layer. Each vendor that
processes call audio or text is a data-handling relationship that must be contracted and kept
**out of the CDE** (which the descope, ADR-0002, makes possible — they never see a PAN).

## Decision

- Route STT, LLM, and TTS to vendors with appropriate data terms (no training on our data,
  defined retention, regional processing as required). Keys live in a secrets manager
  (`infra/livekit.tf`), never in env files or code.
- **No PAN or PII in any vendor-bound payload beyond what the turn requires**, and **none in
  logs/telemetry**: `redaction.py` scrubs live, `postcall/redact.py` scrubs before storage.
- Because of the descope, **no vendor is ever in the cardholder data environment** — the most
  important data-handling property, achieved structurally rather than contractually.

## What we traded

Operational complexity of managing three vendor relationships and their data terms, in
exchange for per-layer control and keeping every vendor out of PCI scope.

## When we'd revisit

Consolidating to fewer vendors if one offers all three layers with acceptable terms and
quality — without compromising the redaction or descope guarantees.
