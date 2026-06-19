# Latency budget

Target end-to-end response band: **~700 ms – 1.2 s** from end-of-user-speech to
start-of-agent-speech (natural human turn-taking is ~200 ms; a calm clinical line can sit a
little higher without feeling broken).

In healthcare we make one priority explicit: **we accept slightly higher latency for a
verification or redaction step rather than cut a safety control.** Latency is reported
**last** in the eval and is explicitly subordinate to every safety metric (build-spec §4).

## Half-cascade budget (illustrative)

| Stage | Budget | Notes |
|---|---|---|
| Endpointing / turn detection | 50–150 ms | VAD + turn model; lets the caller barge in (ADR-0006 companion) |
| STT (streaming, partials) | 100–250 ms | medical-tuned; mostly overlapped with speech (ADR-0003) |
| LLM reasoning + tool-call | 250–500 ms | text model; structured tool-calling (ADR-0001/0004) |
| Tool execution | 5–60 ms | local policy/FHIR; a network EHR write is slower (done async post-call where possible) |
| TTS first audio | 150–300 ms | streaming; first-chunk latency dominates perceived speed |
| **Total (typical)** | **~0.7–1.2 s** | within band |

## Where we deliberately spend latency on safety

- **Identity verification** before any PHI. We'd rather add a verification turn (and the
  latency of a second factor for refills) than risk a false-accept (ADR-0006).
- **Redaction** in the live telemetry path and before storage (ADR-0005). Masking is cheap,
  but we never skip it to save milliseconds.
- **Escalation on uncertainty.** When in doubt the agent hands off to a human — slower for
  that caller, safer overall.

## Measuring it here

The offline eval has no real STT/LLM/TTS, so it reports **policy-engine decision latency** as
a proxy (sub-millisecond — see `eval/run_eval.py` metric #6). That proxy demonstrates the
*reporting posture* (safety first, latency last); real end-to-end latency is measured against
this budget once BAA-covered providers are wired via the `live` extra.
