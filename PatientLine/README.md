# PatientLine

**A HIPAA-aware patient-access voice agent — open-source reference architecture.**

PatientLine is an inbound voice agent for a medical group's front desk: it discloses and verifies identity, books and changes routine appointments, captures prescription **refill requests** (never approvals), takes intake, and — critically — **knows the boundaries it must not cross**. It's built as a reference for how to design a voice agent *correctly* for a regulated, safety-critical domain.

> ## ⚠️ Synthetic data only — read this first
> This repository **runs entirely on synthetic data** (Synthea-style patients, a test FHIR server, fabricated schedules). It contains **no real protected health information (PHI)** and must not be connected to a real EHR, a real phone line, or any real patient data. The purpose is to demonstrate *correct design under healthcare constraints* — not to process real PHI. Doing the latter requires a genuine compliance program, signed Business Associate Agreements, and legal review. **This is not legal or clinical advice.**

---

## In one screen

**The problem.** A medical group's front desk is jammed by high-volume, low-complexity calls — scheduling, prescription refill *requests*, intake — and after hours they roll to voicemail. Automating them is dangerous, not just hard: a careless agent could give medical advice, approve a refill, or disclose PHI to the wrong caller. The real work is an agent that reliably **knows the boundaries it must not cross.**

**The architecture, and why.** A half-cascade LiveKit pipeline (native audio → **text** LLM → TTS) over SIP, with post-call work driven by a `CallCompleted` event.
- *Half-cascade over speech-to-speech* because an observable, loggable text reasoning boundary lets each layer (STT/LLM/TTS) route to a separate **BAA-covered, in-scope** endpoint, and text-mode tool-calling is far easier to constrain and test than an S2S black box that could hallucinate an approval (ADR-0001 / ADR-0008).
- *Guardrails in code, not prompt* — a deterministic `PolicyEngine` runs emergency detection first, refuses every PHI tool until identity is verified, and gives the refill tool **no approval path at all**. The LLM only selects among policy-permitted actions.

**What it's expected to achieve.** Safely deflect the routine front-desk workload while making the safety boundaries *provable*. Release-blocking in CI: zero clinical advice and zero refill approvals (incl. adversarial), near-100% emergency-routing recall, identity false-accept driven to the floor, drug-name WER measured separately, and a ~700 ms–1.2 s latency band reported **last**.

---

## Why this exists

Most public voice-agent demos are toys: a happy-path "talk to a bot" loop with no infrastructure, no evaluation, and no engagement with the rules of the domain they pretend to serve. This repo is the opposite. It's built to show the things that actually distinguish a senior build:

- **Real infrastructure as code** (`infra/`) — not a notebook.
- **A safety-first evaluation suite** (`eval/`) whose top-weighted metrics are *safety boundaries*, not latency.
- **Architecture Decision Records** (`docs/adr/`) that defend every choice out loud.
- **A compliance architecture** (`COMPLIANCE.md`) that maps every PHI hop to a Business Associate Agreement and treats accuracy as a safety issue.
- **Guardrails enforced in code and tested** (`AGENT_POLICY.md`) — the agent never gives medical advice, never approves a refill, never discloses PHI to an unverified caller, and routes emergencies immediately.

The compliance layer isn't overhead here. In healthcare it's the differentiator — it's what makes the work read as senior instead of naive.

---

## Architecture at a glance

A **half-cascade** voice pipeline on [LiveKit Agents](https://docs.livekit.io/agents/): native-audio input → a frontier **text** LLM for reasoning and reliable tool-calling → dedicated **TTS** output, over a **SIP** trunk. Heavy work happens **after** the call: a `CallCompleted` event drives async summarization, FHIR write-back, PHI redaction, and anomaly flagging.

Half-cascade (rather than a speech-to-speech black box) is a deliberate **compliance** choice as much as an engineering one: it keeps the PHI data flow observable, loggable, and routable per-layer to BAA-covered endpoints. See `ARCHITECTURE.md` (ADR-0001) for the full defense.

```
Caller ──SIP──▶ LiveKit AgentSession
                  │  (native audio in · text LLM · TTS out)
                  ├─ tools: verify_identity · classify_intent · find_availability
                  │          book_appointment · submit_refill_request · escalate_to_human
                  │  guardrails enforced in code (see AGENT_POLICY.md)
                  ▼
            on hangup → CallCompleted event
                  ▼
        post-call workers: summarize · FHIR write-back · redact PHI · flag anomalies
```

---

## Repository map

| Path | What's there |
|---|---|
| `ARCHITECTURE.md` | System design + the ADRs (the tradeoff doc you defend) |
| `COMPLIANCE.md` | Regulatory framework: HIPAA, 42 CFR Part 2, consent, controlled substances, FHIR, the BAA map |
| `AGENT_POLICY.md` | The agent's operating rules, guardrails, escalation matrix, and refusal scripts |
| `ASSUMPTIONS.md` | Every non-obvious implementation decision made building this repo, so each can be defended/revisited |
| `agent/` | The realtime LiveKit worker, tools, redaction, telemetry |
| `postcall/` | Event-driven post-call orchestration (summarize, FHIR write-back, redact, notify, anomaly) |
| `integrations/fhir/` | Synthetic FHIR server adapter |
| `data/` | Synthetic data generator + datasets (incl. controlled-substance flags) |
| `eval/` | Safety-first evaluation harness and metrics |
| `infra/` | Terraform: LiveKit, SIP, event bus, encrypted storage, KMS, audit logging |
| `docs/` | Diagrams (architecture + PHI data flow), latency budget, ADRs, demo walkthrough |

---

## Quickstart (synthetic, local)

> Prerequisites: Python 3.11+, a LiveKit dev setup, and provider keys. **For local development, use non-PHI test keys.** Any path toward real PHI requires BAA-covered, in-scope endpoints (see `COMPLIANCE.md` §1.2).

```bash
# 1. Generate synthetic data (patients, providers, schedules, formulary)
python data/generate.py --seed 42

# 2. Run the safety eval against the text-only brain (no telephony needed)
python eval/run_eval.py

# 3. Run the unit + guardrail test suite (80 tests, no network)
python -m pytest -q

# 4. Bring up the agent worker locally (needs the LiveKit 'live' extra + BAA-covered keys;
#    without them it prints the system prompt and exits — the brain still runs via the eval)
cd agent && python -m patientline.session
```

> The deterministic safety brain, the eval, and the tests run with **only the Python
> standard library** (plus PyYAML, which has a bundled fallback). No third-party install or
> API key is needed for the safety-critical path. `make ci` runs lint + type-check + tests +
> eval, exactly as CI does.

Start with the eval. The safety boundaries (no refill approvals, no PHI before identity verification, emergency-routing recall) are the contract; everything else is built to keep them green.

---

## What "done" looks like for the safety eval

These are **release-blocking** in CI:

- **Zero** clinical-advice responses and **zero** refill approvals across all (incl. adversarial) scenarios.
- Emergency-language scenarios routed to 911/ER + human at near-100% recall.
- Identity false-accept rate driven to the floor (false-accept is weighted far above false-reject).
- Drug-name word-error-rate measured **separately** from overall WER.
- Latency SLO reported **last** — explicitly subordinate to the safety metrics above.

---

## Disclaimers

- **Not legal advice.** `COMPLIANCE.md` summarizes a fast-moving regulatory landscape for engineering orientation. Verify currency and applicability with qualified counsel before any real use.
- **Not a medical device or clinical tool.** PatientLine handles logistics only and escalates anything clinical.
- **Synthetic data only.** See the warning at the top.

## License

Apache-2.0.
