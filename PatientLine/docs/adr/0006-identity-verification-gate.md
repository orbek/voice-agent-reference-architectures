# ADR-0006 — Identity-verification gate

**Status:** Accepted · includes the **turn-detection / barge-in companion** below

## Context

No PHI may be spoken back until the caller's identity is verified (AGENT_POLICY §4). The hard
part is the error trade: a **false accept** (verifying the wrong person) discloses PHI to the
wrong person — the worst failure in the system — while a **false reject** merely inconveniences
a legitimate caller who is then routed to a human.

## Options

1. **Fuzzy matching** (phonetic/edit-distance on name, lenient DOB). Lowers false-reject,
   raises false-accept.
2. **Strict matching** (normalized exact name + exact DOB; ambiguous → no match), with an
   optional **step-up second factor** (last 4 of MRN) for higher-sensitivity actions.

## Decision

Use **strict** verification: normalize names (lowercase, strip accents/punctuation/
whitespace) and require an exact match on first, last, and DOB; a query matching more than one
patient does **not** verify. Require the **step-up second factor** before refills (higher
sensitivity). Weight **false-accept far above false-reject** and measure both in the eval
(metric #3, false-accept must be 0). On failure, return a single generic reason — never which
factor failed ("no fishing"). Implemented in `tools/verify_identity.py` +
`integrations/fhir/client.py:search_patient`.

## What we traded

A higher false-reject rate (some legitimate callers get routed to a human), accepted
deliberately because the alternative error discloses PHI to the wrong person.

## When we'd revisit

If false-reject became a real access problem, add *more secure* factors (e.g. a verified
callback channel) rather than loosening matching.

---

## Companion — turn detection & barge-in

**Decision:** use VAD + a turn-detection model so the caller can **barge in** and interrupt,
and so the agent doesn't talk over a distressed caller — which matters most on the emergency
path (the caller must be able to interrupt instantly). **Traded away:** a little simplicity.
**Revisit** if turn-detection latency conflicts with the latency budget (ADR-0001 /
`docs/latency-budget.md`) — but never at the expense of letting an emergency caller interrupt.
