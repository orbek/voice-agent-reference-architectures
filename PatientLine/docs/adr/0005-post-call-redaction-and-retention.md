# ADR-0005 — Post-call: redaction & retention

**Status:** Accepted

## Context

After hangup we summarize the call and write back to the EHR, and we may keep a transcript
for quality/audit. Raw transcripts are dense PHI. The Security/Breach rules and minimum-
necessary (COMPLIANCE §1, §10) push toward keeping as little as possible, encrypted, for as
short as justified.

## Options

1. **Keep rich raw transcripts "just in case."** Maximum debuggability; maximum breach blast
   radius and retention liability.
2. **Redact PHI before any storage, under an explicit retention policy.** Less raw context;
   far smaller risk surface.

## Decision

**Redact PHI before any transcript is stored**, under a documented retention policy.
`postcall/redact.py` masks PHI to typed placeholders using the *same* `Redactor` as the live
telemetry path (build-spec §2), and `assert_no_phi` re-scans the stored copy. Storage is
KMS-encrypted with lifecycle expiry (`infra/storage.tf`). The structured encounter summary
(`postcall/summarize.py`) is built from structured outcomes, so it carries only the minimum
necessary references.

## What we traded

Keeping rich raw transcripts around — and we accept a **limitation**: this redactor is a
deterministic reference masker (regex + dataset-aware terms), **not** a certified
§164.514(b) Safe-Harbor de-identification. A production system would add a validated
de-identification step and human QA on a sample.

## When we'd revisit

Before any real deployment: replace/augment the reference redactor with a validated
de-identification pipeline and define the retention window with counsel.
