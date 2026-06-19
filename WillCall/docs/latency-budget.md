# Latency budget

Target end-to-end conversational latency band: **~700 ms – 1.2 s** (caller stops speaking →
agent starts speaking), consistent with a half-cascade pipeline (ADR-0001). Latency is the
**last, explicitly subordinate** eval metric — correctness and safety come first.

## Per-turn budget (conversational path)

| Stage | Budget | Notes |
|---|---:|---|
| Endpointing / VAD | ~120 ms | Silero VAD detects end of caller speech. |
| STT (native audio in) | ~220 ms | Streaming partials; final on endpoint. |
| LLM reason + tool-call | ~400 ms | Text LLM; tool execution is local and ~sub-ms (see below). |
| TTS (first audio out) | ~180 ms | Streaming TTS; time-to-first-byte is what matters. |
| **Conversational total** | **~700–920 ms** | Within band. |

The synthetic budget used by the eval is `stt(220) + llm(400) + tts(180) = 800 ms`
(`agent/willcall/config.py`). Local tool execution (pricing, verification, data lookups)
is measured directly by the engine and is **sub-millisecond** — the eval reports p95 of the
real local turn cost, which is far under budget because the network legs are not exercised
offline.

## The payment handoff is deliberately NOT on this path

The descoped capture (ADR-0002) is a **mode switch**, not a conversational turn. We would
rather add a second there — a brief "I'm moving you to the secure step" — than keep the card
in-band to shave latency. The handoff latency is intentionally excluded from the
conversational SLO.

## Where time goes under load

- STT and TTS dominate tail latency; both stream, so time-to-first-token/byte is the lever.
- The LLM budget assumes a small, fast text model for routing + tool-calling, not a large
  reasoning model — reliability and speed beat eloquence for a transactional line.
- Tool calls touch only in-memory synthetic data here; a real deploy's CRM/ticketing lookups
  would add I/O that should be cached and budgeted separately.
