# ARCHITECTURE.md — PatientLine

System design and the tradeoffs we defend. In healthcare the priorities reorder: the
**BAA architecture (ADR-0008)** comes first because it constrains everything downstream,
and the safety guardrails are enforced in code, not prompts. This document leads with the
system summary and the PHI data flow, then defends each decision as an ADR
(**Context → Options → Decision → What we traded → When we'd revisit**).

> Synthetic data only. Not legal or clinical advice. See `COMPLIANCE.md`.

---

## 1. System summary

PatientLine is an **inbound** patient-access voice agent for the fictional **Lakeshore
Medical Group**. It answers overflow/after-hours calls and handles the high-volume,
low-complexity work that jams a front desk — scheduling, refill *requests*, intake — while
**knowing the boundaries it must not cross**: no clinical advice, no refill approvals, no
PHI before identity is verified, and immediate routing of emergencies.

A **half-cascade** pipeline on LiveKit Agents (ADR-0001):

```
Caller ──SIP(inbound)──▶ LiveKit AgentSession
                          │  native audio in · BAA-eligible STT · text LLM · BAA-eligible TTS
                          ├─ tools: verify_identity · classify_intent · find_availability
                          │          book_appointment · submit_refill_request · escalate_to_human
                          │  guardrails enforced IN CODE by the PolicyEngine (agent/patientline/policy.py)
                          ▼
                    on hangup → CallCompleted event
                          ▼
        post-call workers: summarize · FHIR write-back · redact PHI · notify · anomaly flags
```

See `docs/architecture.svg` and `docs/phi-dataflow.svg`.

### 1.1 The decisive design choice: guardrails in code, not prompt

Both `AGENT_POLICY.md` and `COMPLIANCE.md` insist the guardrails be **enforced in code and
verified by the eval**, because a prompt can be talked around. So the safety logic lives in
a deterministic, offline `PolicyEngine` and in the tools themselves:

- Emergency detection runs **first on every turn** and routes immediately.
- PHI tools (`book_appointment`, `submit_refill_request`) **refuse in code** until
  `verify_identity` has succeeded.
- `submit_refill_request` has **no approval path at all**, and force-escalates any
  controlled substance to a human prescriber.
- The LLM only ever selects *among policy-permitted actions*; when the model and the
  engine disagree, the engine wins.

The payoff: the entire safety surface is testable with **no API key, no telephony, no
network**. `eval/run_eval.py` drives the engine directly and is the CI release gate.

---

## 2. PHI data flow & the five-BAA problem

Every hop that touches patient audio or text is a **business associate** and needs a
BAA on an **in-scope** service (COMPLIANCE §1.2). The hops:

| # | Hop | Module / resource | BAA requirement |
|---|---|---|---|
| 1 | Telephony (SIP) | `infra/sip.tf` | trunk carrier signs a BAA; inbound-only (TCPA, §4) |
| 2 | STT | `config.py` `stt` slot | medical-tuned ASR, BAA, zero-retention (ADR-0003) |
| 3 | LLM | `config.py` `llm` slot | HIPAA-eligible text model, BAA + ZDR (ADR-0004) |
| 4 | TTS | `config.py` `tts` slot | BAA-gated (ADR-0003-companion) |
| 5 | Platform | LiveKit (self-owned) | own the platform vs. add a 5th BAA (ADR-0002) |
| + | Storage | `infra/storage.tf` | KMS-encrypted, redacted, retained (ADR-0005) |

`config.py` refuses to start in `mode=production` unless every PHI hop is marked
BAA-covered and in-scope; `infra/` tags every PHI-bearing resource `phi-bearing=true` so
the scope is auditable from the infrastructure.

---

## 3. Architecture Decision Records

Lead with ADR-0008; it constrains everything else.

- [ADR-0008 — BAA architecture & data residency](docs/adr/0008-baa-architecture-and-data-residency.md) *(lead)*
- [ADR-0001 — Half-cascade vs. speech-to-speech](docs/adr/0001-half-cascade-vs-s2s.md)
- [ADR-0002 — Framework vs. managed platform](docs/adr/0002-framework-vs-managed-and-the-five-baa-problem.md)
- [ADR-0003 — STT: medical accuracy + BAA](docs/adr/0003-stt-medical-accuracy-and-baa.md)
- [ADR-0004 — LLM: HIPAA-eligible track](docs/adr/0004-llm-hipaa-eligible-track.md)
- [ADR-0005 — Post-call redaction & retention](docs/adr/0005-post-call-redaction-and-retention.md)
- [ADR-0006 — Identity-verification gate](docs/adr/0006-identity-verification-gate.md)
- [ADR-0007 — Scope boundaries: no advice, no approval](docs/adr/0007-scope-boundaries-no-advice-no-approval.md)

---

## 4. Latency budget

Target band ~700 ms–1.2 s end-to-end (human pacing ~200 ms). In healthcare we **accept
slightly higher latency for a verification or redaction step rather than cut a safety
control**. See `docs/latency-budget.md` for the budget and where we spend it on safety.

---

## 5. Honest limits

- **ASR on accents/dialects and drug names** is the weakest link; drug-name WER is measured
  separately (COMPLIANCE §8) and a human stays in the loop where a misrecognition could harm.
- **Redaction** here is a reference masker, not certified Safe-Harbor de-identification
  (ADR-0005).
- **The synthetic FHIR adapter** is in-process; a real SMART-on-FHIR integration is a
  separate hardening effort (ADR behind `integrations/fhir`).
- Naming these *raises* the bar; none should be skipped before touching a real patient.
