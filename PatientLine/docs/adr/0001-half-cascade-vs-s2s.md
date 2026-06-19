# ADR-0001 — Half-cascade vs. full speech-to-speech

**Status:** Accepted

## Context

A voice agent can be built as a single speech-to-speech (S2S) model (audio in → audio out)
or as a **half-cascade** pipeline: native-audio input → a **text** LLM for reasoning and
tool-calling → a dedicated **TTS** for output. The choice affects observability,
tool-calling reliability, and — decisively here — where PHI flows.

## Options

1. **Full speech-to-speech.** Lowest latency, most natural prosody. But it's a black box:
   PHI enters and leaves as audio with no observable text boundary, tool-calling is less
   reliable, and you can't route individual layers to specific BAA-covered endpoints.
2. **Half-cascade.** Native-audio in → text LLM → TTS out. Observable text at the reasoning
   boundary, reliable structured tool-calls, and each layer is independently routable to a
   BAA-covered, in-scope endpoint.

## Decision

Use the **half-cascade** pipeline. This is now a **compliance** argument as much as an
engineering one: keeping the PHI flow as observable, loggable, per-layer-routable text is
what makes the BAA architecture (ADR-0008) and the in-code guardrails (ADR-0007) possible.
The refill/scheduling boundary logic must not hallucinate an approval, and reliable
text-mode tool-calling is far easier to constrain and test than S2S intent.

## What we traded

Some end-to-end latency and prosodic naturalness (ADR-0003-companion keeps the voice calm
and clear rather than maximally expressive). We accept that trade; in healthcare a slightly
slower, observable pipeline beats a fast black box.

## When we'd revisit

If an S2S model became available under a BAA with an **observable, loggable** intermediate
representation and equally reliable constrained tool-calling, the latency win could justify
revisiting — but not before.
