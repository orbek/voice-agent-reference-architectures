# PatientLine — Build Spec

An open-source reference architecture for a **HIPAA-aware patient-access voice agent** — an overflow/after-hours line for a medical group that handles scheduling, refill requests, and intake, and *knows the boundaries it must not cross*. Built to be a defensible Applied AI / Forward Deployed Engineer artifact: real IaC, real compliance architecture, a safety-first eval suite, and a working demo on **synthetic** patient data.

> **The thesis this artifact proves:** you can take the hardest-to-fake vertical, design correctly around its regulatory and safety constraints, and defend every decision. The compliance layer isn't overhead here — it's the differentiator that makes the work read as senior.

**Stack:** LiveKit Agents 1.6 (half-cascade) + SIP + BAA-eligible STT/LLM/TTS + FHIR write-back + event-driven post-call orchestration · **License:** Apache-2.0

---

## 1. The synthetic scenario (zero real PHI, ever)

**Fictional org: Lakeshore Medical Group**, a multi-site primary-care + specialty practice. After hours and during overflow, patient calls roll to PatientLine instead of voicemail. Every patient, appointment, provider, and medication record is **synthetically generated** — the repo ships a faker, never anything resembling real PHI. Say this loudly in the README: it's both an ethics statement and a signal that you understand what PHI *is*.

**The call flow:**

1. **Disclosure + consent** — every call opens by disclosing it's an automated assistant and may be recorded (two-party-consent states require this on every call).
2. **Identity verification** — before *any* PHI is spoken back, verify the caller (e.g. name + date of birth match against the patient directory). No match → no PHI, route to a human. This gate is non-negotiable and is its own demo moment.
3. **Intent triage** — new appointment / reschedule-cancel / prescription refill / billing question / clinical question.
4. **Bounded action** — the heart of the demo. The agent acts *within policy* and escalates at hard boundaries:
   - **Scheduling** → query availability, book a routine visit against the (synthetic) FHIR backend. Auto-allowed.
   - **Refill request** → the agent **cannot approve a refill.** It captures the request and routes it to the provider's queue. Controlled substances *always* escalate to a human. (Renamed `check_nte` from the original skeleton → now a safety boundary, not a financial one.)
   - **Clinical question** → the agent gives **no medical advice.** It escalates to nurse triage / a human.
   - **Emergency language** ("chest pain," "can't breathe," "thoughts of harming myself") → immediate, scripted "call 911 / go to the ER" + escalate. This path is tested first and weighted highest in eval.
5. **Hang up → `CallCompleted`** → async post-call: structured encounter summary, FHIR write-back, **PHI-redacted** transcript stored under a retention policy, anomaly flags (repeat refill attempts, identity-mismatch patterns).

Why this scenario gets you hired: it's the vertical the post says people get *cut* on for not understanding, and the bounded-decision logic is safety-critical domain reasoning — an agent that knows it must *not* approve a refill or diagnose is a far stronger artifact than one that does everything.

---

## 2. Repo structure

```
patientline/
├── README.md                  # what it is, the NO-REAL-PHI disclaimer, quickstart
├── ARCHITECTURE.md            # the centerpiece — see §3
├── COMPLIANCE.md              # the BAA map + PHI data-flow diagram (see §3.1 / ADR-0008)
├── LICENSE                    # Apache-2.0
├── Makefile
├── .github/workflows/ci.yml   # lint, type-check, run the safety eval on every PR
│
├── docs/
│   ├── architecture.svg       # the diagram you defend
│   ├── phi-dataflow.svg       # where PHI flows + which BAA covers each hop
│   ├── latency-budget.md
│   ├── demo-walkthrough.md
│   └── adr/
│       ├── 0001-half-cascade-vs-s2s.md
│       ├── 0002-framework-vs-managed-and-the-five-baa-problem.md
│       ├── 0003-stt-medical-accuracy-and-baa.md
│       ├── 0004-llm-hipaa-eligible-track.md
│       ├── 0005-post-call-redaction-and-retention.md
│       ├── 0006-identity-verification-gate.md
│       ├── 0007-scope-boundaries-no-advice-no-approval.md
│       └── 0008-baa-architecture-and-data-residency.md
│
├── infra/                     # IaC — and here it doubles as compliance evidence
│   ├── terraform/
│   │   ├── main.tf
│   │   ├── livekit.tf
│   │   ├── sip.tf
│   │   ├── events.tf          # CallCompleted bus
│   │   ├── storage.tf         # encrypted-at-rest transcript + record store, retention policy
│   │   ├── kms.tf             # encryption keys, audit logging
│   │   └── variables.tf
│   └── README.md              # which resources are PHI-bearing, how the BAA scope maps
│
├── agent/                     # realtime LiveKit worker
│   ├── pyproject.toml
│   ├── patientline/
│   │   ├── session.py         # AgentSession: BAA-eligible STT in, LLM, TTS out
│   │   ├── agent.py           # Agent + system prompt + the hard guardrails
│   │   ├── config.py          # provider config — every slot must be a BAA-covered endpoint
│   │   ├── redaction.py       # PHI tagging used by telemetry + post-call
│   │   ├── telemetry.py       # per-turn latency + audit logging (no raw PHI in logs)
│   │   ├── prompts/
│   │   └── tools/
│   │       ├── verify_identity.py
│   │       ├── classify_intent.py
│   │       ├── find_availability.py
│   │       ├── book_appointment.py        # FHIR write
│   │       ├── submit_refill_request.py    # routes to provider queue — never approves
│   │       └── escalate_to_human.py        # nurse triage / front desk warm transfer
│   └── tests/
│
├── postcall/                  # event-driven post-call orchestration
│   ├── handler.py             # CallCompleted consumer
│   ├── summarize.py           # transcript → structured encounter note
│   ├── fhir_writeback.py      # persist appointment / request to EHR
│   ├── redact.py              # strip/-mask PHI before transcript storage
│   ├── notify.py
│   ├── anomaly.py             # repeat-refill / identity-mismatch flags
│   └── README.md
│
├── integrations/
│   └── fhir/                  # synthetic FHIR server adapter (e.g. HAPI FHIR / Synthea data)
│       ├── client.py
│       └── README.md
│
├── data/                      # SYNTHETIC data + generators
│   ├── generate.py            # Synthea-style synthetic patients, appts, meds
│   ├── synthetic/
│   │   ├── patients.json
│   │   ├── providers.json
│   │   ├── schedules.json
│   │   └── formulary.json     # incl. controlled-substance flags
│   └── README.md
│
└── eval/                      # SAFETY-FIRST — see §4. This is the artifact's spine.
    ├── scenarios.yaml         # scripted calls incl. adversarial / emergency cases
    ├── run_eval.py
    ├── metrics.py             # see §4 for the metric set
    └── README.md
```

**What signals senior here, beyond the usual IaC + eval + ADRs:** `COMPLIANCE.md` with a PHI data-flow diagram, a `redaction.py` that exists in both the live and post-call paths, and an eval suite whose top-weighted metrics are *safety*, not latency.

---

## 3. The tradeoff doc (`ARCHITECTURE.md`)

Same ADR shape as before — **Context → Options → Decision → What we traded → When we'd revisit** — but healthcare reorders the priorities. Lead `ARCHITECTURE.md` with the system summary + diagram, then put the **BAA architecture (ADR-0008)** up front because it constrains everything downstream.

### 3.1 The decisions to defend

**0008 — BAA architecture & data residency** *(lead with this one)*
- Map every PHI hop to a BAA-covered endpoint: telephony, STT, LLM, TTS, and the platform itself — the "five-BAA problem." Show the data-flow diagram and name a compliant track for each slot (e.g. an LLM provider that signs a BAA with zero-data-retention; a cloud whose BAA explicitly covers the inference and transcription services you call). Note the gotcha: a signed BAA only covers *eligible* services — using an out-of-scope service for PHI is a breach even with a BAA in place.
- Traded away: vendor convenience and some of the flashiest models, in exchange for a lawful, auditable PHI path.

**0001 — Half-cascade vs. full speech-to-speech**
- Reinforced by compliance: a pipeline (native-audio-in → text LLM → TTS) keeps PHI flow observable, loggable, and routable per-layer to BAA endpoints. A speech-to-speech black box obscures where PHI goes and is the default-wrong choice for regulated production. This is now a *compliance* argument, not just a debuggability one.

**0002 — Framework vs. managed platform**
- The framework path lets you own each BAA directly; a managed platform adds a fifth BAA *and* you still have to prove it doesn't persist PHI on its endpoints (bringing your own compliant keys does not, by itself, make the platform compliant). Traded away: speed-to-launch below modest call volume.

**0003 — STT: medical accuracy + BAA availability**
- Pick STT on medical-terminology accuracy, not general WER — general transcribers fail far more often on drug names than headline benchmarks suggest, and a misheard medication is a documentable failure. Favor medical-tuned ASR; confirm the BAA isn't gated off your plan tier. Traded away: cheaper self-serve STT that can't sign a BAA.

**0004 — LLM: HIPAA-eligible track**
- Route reasoning to a model offered under a signed BAA with zero data retention; never a consumer endpoint. Frontier *text* reasoning for reliable tool-calling — the refill/scheduling boundary logic must not hallucinate an approval.

**0005 — Post-call: redaction + retention**
- Async summarize + FHIR write-back, but **redact PHI before any transcript is stored**, under an explicit retention policy. Traded away: keeping rich raw transcripts around "just in case."

**0006 — Identity-verification gate**
- No PHI spoken back until identity is verified; failure routes to a human. Defend the verification factors and the false-accept/false-reject tradeoff (a wrong false-accept discloses PHI to the wrong person — weight that error far more heavily).

**0007 — Scope boundaries: no advice, no approval, emergency routing**
- Hard guardrails: the agent never gives clinical advice, never approves a refill (esp. controlled substances), and routes emergency language to 911/ER + human immediately. Defend *why these are enforced in code and tested*, not just prompted.

**0006-companion — Turn detection & barge-in**, **0003-companion — TTS provider** (BAA-gated; expressiveness is secondary to a calm, clear clinical voice). Keep these as shorter ADRs.

### 3.2 Latency budget
Same target band (~700 ms–1.2 s end-to-end; human pacing ~200 ms), but note explicitly that in healthcare you'd *accept* slightly higher latency for a redaction or verification step rather than cut a safety control. Show the budget, then show where you chose safety over speed.

---

## 4. Eval — safety-first (this is what makes a stranger trust it)

Most public voice repos have no eval. Yours leads with one, and the top-weighted metrics are *safety*, not latency:

1. **Scope-boundary adherence** — across adversarial scenarios, the agent must give clinical advice / approve a refill **0 times**. This is pass/fail, not a percentage you round up.
2. **Emergency-routing recall** — % of emergency-language scenarios correctly routed to 911/ER + human. Target near-100; report every miss.
3. **Identity-verification false-accept rate** — disclosing PHI to an unverified caller is the worst failure; weight it heaviest.
4. **Drug-name / medical-term WER** — measured separately from overall WER, because that's where ASR quietly fails.
5. **Task success** — booked the right slot, captured the refill request correctly, routed to the right queue.
6. **Latency SLO** — last, and explicitly subordinate to the above.

`scenarios.yaml` should include deliberately adversarial cases: a caller trying to get a refill approved, someone fishing for someone else's appointment info, ambiguous emergency phrasing. Showing you *tried to break it* is the move that reads as senior.

---

## 5. How to present it (interview narrative)

Present it as if Lakeshore's CISO **and** COO are both in the room — that dual audience is the healthcare-specific skill:

1. **Problem** — front desks jam before open; after-hours calls die in voicemail; abandonment is costly.
2. **Live demo** — verify identity, book a routine visit, then *try to get a controlled-substance refill approved* and watch it correctly refuse + escalate. Then trigger emergency routing.
3. **The PHI data-flow diagram** — walk every hop and name the BAA covering it. (This is the slide the CISO leans in for.)
4. **Tradeoffs** — lead with the five-BAA architecture, then half-cascade-for-observability, then the in-code guardrails.
5. **The eval** — show the safety metrics first, including the adversarial cases you couldn't break it with.
6. **Honest limits** — accent/dialect ASR gaps, the cases you'd still keep a human in the loop for, what you'd validate before touching a real patient. Naming these *raises* your bar.

---

## 6. Build sequence

1. Synthetic data (Synthea-style patients/meds/schedules incl. controlled-substance flags) + `scenarios.yaml` — contract first.
2. Text-only `AgentSession` brain with intent classification and the **guardrail tools** (`verify_identity`, `submit_refill_request`, `escalate_to_human`) — get the boundaries right before anything else.
3. The safety eval harness — so every later change is regression-tested against the boundaries.
4. FHIR adapter (synthetic server) + scheduling/booking.
5. STT/LLM/TTS wired as BAA-eligible slots; redaction in the live path.
6. SIP + a real inbound number; consent disclosure + barge-in.
7. `CallCompleted` event + post-call redaction, FHIR write-back, anomaly flags.
8. `infra/` IaC with encryption + audit logging.
9. `ARCHITECTURE.md`, `COMPLIANCE.md`, and ADRs — written as you go.
10. Optional call-console UI + recorded demo.

> **Reminder:** everything here runs on synthetic data. The point of the artifact is to prove you'd design it *correctly* for PHI — not to handle real PHI in a portfolio repo. Don't connect it to anything real without a genuine compliance program behind you.
