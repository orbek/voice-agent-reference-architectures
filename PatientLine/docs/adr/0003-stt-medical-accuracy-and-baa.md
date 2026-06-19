# ADR-0003 — STT: medical accuracy + BAA availability

**Status:** Accepted · includes the **TTS companion** below

## Context

Transcription accuracy in healthcare is a **safety-and-compliance** issue, not just UX.
General-purpose ASR fails on medical terminology — especially **drug names** — far more often
than headline word-error-rate (WER) benchmarks suggest; clinical-audio studies report
drug-name error rates several times the overall WER. A misheard medication is a documentable
PHI-handling failure (COMPLIANCE §8).

## Options

1. **Cheap self-serve general ASR.** Good headline WER, easy to wire — but weak on drug names
   and often can't sign a BAA on the self-serve tier.
2. **Medical-tuned ASR under a BAA.** Better medical-term accuracy; BAA available (sometimes
   only on higher tiers — verify it isn't gated off your plan).

## Decision

Select STT on **medical-term accuracy**, not general WER, and require a BAA that covers the
plan tier we use. Measure **drug-name WER separately** from overall WER in the eval
(`eval/metrics.py`), and keep a human in the loop wherever a misrecognition could cause harm.
The `config.py` `stt` slot is marked `zero_retention=True`.

## What we traded

Cheaper self-serve STT that can't sign a BAA, and some general-domain WER headroom, for
accuracy where it matters clinically.

## When we'd revisit

If a general ASR closed the drug-name gap (validated by our separate drug-name WER metric)
and offered an in-scope BAA, the cost trade could change.

---

## Companion — TTS provider

**Decision:** pick TTS that is **BAA-gated** first; expressiveness is secondary to a calm,
clear clinical voice. A patient-access line should sound steady and intelligible, not
theatrical. The `config.py` `tts` slot carries the BAA requirement. **Traded away:** the most
expressive voices when they lack a BAA. **Revisit** if an expressive voice gains an in-scope
BAA without sacrificing clarity.
