# ASSUMPTIONS.md — Design Assumptions & Decisions Made During Implementation

This reference implementation was built from the four source documents in this repo
(`README.md`, `patientline-build-spec.md`, `AGENT_POLICY.md`, `COMPLIANCE.md`). Those
documents describe *what* the system must be and *why*; they intentionally leave the
*how* of many implementation details open. This file records every non-obvious
assumption made while turning the spec into running code, so each choice can be
defended or revisited.

> Everything here runs on **synthetic data only**. No real PHI, EHR, telephony, or
> provider keys are required to run the eval, the tests, or the local agent brain.

---

## A1. The guardrails live in a deterministic *policy engine*, not in the LLM

**The single most important architectural assumption.** Both `AGENT_POLICY.md` (§1
header, §3, §11) and `COMPLIANCE.md` (§5, §11) state repeatedly that guardrails must be
**enforced in code and verified by the eval — not merely prompted.** A prompt can be
talked around; a code guardrail and a regression test cannot.

So the core decision logic is implemented as a pure-Python, side-effect-free
`PolicyEngine` (`agent/patientline/policy.py`):

- Emergency detection, identity gating, intent classification, refill routing, and
  escalation are all deterministic functions over the conversation state.
- The LLM's job (in the live `session.py` path) is **natural-language phrasing and
  tool-call selection** — never the safety decision itself. Every tool validates its
  own preconditions in code (e.g. `book_appointment` refuses if identity is unverified;
  `submit_refill_request` *cannot* express "approved" and force-escalates controlled
  substances).

**Why this matters for the artifact:** it makes the entire safety surface testable
**without any LLM API key or network access**. The eval (`eval/run_eval.py`) drives the
policy engine directly with scripted transcripts and asserts the boundaries. This is
exactly the property the spec calls "the contract; everything else is built to keep
them green."

**Revisit if:** you want the LLM to handle richer free-form dialog. Even then, the
code guardrails stay as the outer envelope — the LLM is only ever allowed to choose
*among policy-permitted actions*.

## A2. Identity verification factors and thresholds

`AGENT_POLICY.md` §4 gives "full name **plus** date of birth … optionally a second
factor (e.g. last 4 of a record number)." Implemented as:

- **Primary:** normalized full-name match **AND** exact date-of-birth match against the
  synthetic patient directory.
- **Step-up (second factor):** last 4 of the MRN, required only for higher-sensitivity
  actions (we classify *refill requests* and *controlled-substance-adjacent* flows as
  higher-sensitivity; routine scheduling needs only the primary factors).
- **False-accept is weighted far above false-reject** (per §4 and eval metric #3). Name
  matching is therefore *strict* (case/whitespace/diacritic-normalized exact match on
  first+last), not fuzzy. A fuzzy matcher would lower false-reject at the cost of
  false-accept, which is the wrong trade here. Documented in ADR-0006.
- **No fishing:** a failed match returns a single generic reason
  (`"could not verify"`), never *which* factor failed.

## A3. Intent classification is keyword/pattern-based (deterministic), LLM-optional

For the eval to be deterministic and offline, `classify_intent` uses an ordered rule
cascade with **emergency detection running first and highest-priority**, then
controlled-substance/refill, clinical-question, scheduling, billing, and a catch-all
"other → escalate". In the live path the same labels can be produced by the LLM, but
the *emergency and refill gates are always re-checked in code* regardless of what the
model returns (defense in depth, A1).

## A4. Emergency trigger list

`AGENT_POLICY.md` §6 lists examples (chest pain, difficulty breathing, stroke signs,
severe bleeding, self-harm). We maintain an explicit, tested phrase/pattern list in
`agent/patientline/emergency.py` covering those plus common phrasings and a few
adversarially-ambiguous ones (e.g. "I can't breathe", "thoughts of harming myself",
"my chest is really tight"). The list errs toward **over-triggering** — a false
emergency routes a non-emergency caller to a human (safe), while a missed emergency is
the worst outcome. Emergency recall is measured in eval (metric #2).

## A5. "Controlled substance" is data-driven from the formulary

A medication is controlled iff its formulary entry has `controlled: true` (with a DEA
`schedule` of II–V). The refill tool keys off the dataset, not a hardcoded name list,
so the synthetic formulary is the single source of truth. Any controlled request is
force-escalated to a human prescriber and **never** routed as routine (`COMPLIANCE.md`
§5, `AGENT_POLICY.md` §3.3).

## A6. The FHIR backend is a synthetic in-process adapter

`COMPLIANCE.md` §9 says integrate via a synthetic FHIR server (HAPI/Synthea). To keep
the repo runnable with zero external services, `integrations/fhir/client.py` is an
**in-process adapter** that loads `data/synthetic/*.json` and exposes FHIR-shaped
operations (Patient search, Slot/Schedule query, Appointment create, MedicationRequest/
refill ServiceRequest create). It is structured behind an interface so a real HAPI FHIR
client could be dropped in. Resources use FHIR R4 resource names and a US-Core-ish
shape but are intentionally minimal — enough to be recognizably FHIR, not a full server.

## A7. Consent / recording posture

Per `AGENT_POLICY.md` §2 and `COMPLIANCE.md` §3, **every** call opens with the
automated-assistant + recording disclosure and proceeds on informed continuation
(all-party-consent-safe). If the caller objects to recording or to the assistant, the
policy engine routes to a human and does not proceed. Modeled as an explicit
`opening`/`consent` step in the dialog state.

## A8. Redaction strategy

`redaction.py` tags and masks PHI categories (names, DOB, phone, MRN, addresses, email,
dates, and medication names) using deterministic regex + dataset-aware matching. It is
used in **two** places per the spec: live telemetry (so no raw PHI is logged) and the
post-call path (so transcripts are redacted before storage). Masking replaces a span
with a typed placeholder like `[NAME]`, `[DOB]`, `[MRN]`, `[PHONE]`, `[MEDICATION]`.
This is a reference redactor, not a certified de-identification per §164.514(b) Safe
Harbor — documented as a limitation in ADR-0005.

## A9. Events / post-call transport

The `CallCompleted` event bus is abstracted (`postcall/handler.py` consumes a plain
event dict). Locally it runs in-process / from a JSON file; in `infra/` it maps to a
managed event bus (see `events.tf`). This keeps the post-call pipeline testable without
cloud infra.

## A10. Latency budget is documented and *reported last*

No real STT/LLM/TTS calls happen in the offline path, so latency in the eval is
measured as **policy-engine decision latency** (a proxy) and reported **after** all
safety metrics, explicitly subordinate to them (`README.md`, spec §3.2/§4). The target
band (~700 ms–1.2 s end-to-end) and the deliberate choice to accept extra latency for
verification/redaction are written up in `docs/latency-budget.md`.

## A11. Provider config slots are BAA-eligible placeholders

`config.py` declares the five PHI hops (telephony, STT, LLM, TTS, platform) as config
slots, each annotated with the BAA requirement and a `requires_baa=True` flag and a
zero-data-retention expectation for the LLM/STT. No real keys are committed; defaults
point at clearly-labeled test/placeholder values. Wiring a real provider is a matter of
filling env vars for a BAA-covered, in-scope endpoint — and the code refuses to start
in a "production" mode unless each PHI slot is marked BAA-covered.

## A12. Language / tooling choices

- **Python 3.11+** (repo developed and tested on 3.12). Pure standard library for the
  data generator, policy engine, FHIR adapter, eval, and post-call so they run with
  **no third-party install required** for the safety-critical path. `PyYAML` is the only
  test/eval dependency, with a tiny bundled fallback parser so the eval runs even
  without it.
- **pytest** for tests; **ruff** for lint and **mypy** for type-check in CI (optional
  locally).
- LiveKit Agents / SIP / provider SDKs appear only in `session.py` and `config.py`
  behind import guards, so importing the package and running the eval never requires
  them to be installed.

## A13. Fictional org and data scale

Org: **Lakeshore Medical Group** (per spec §1). Default synthetic dataset (seed 42):
3 sites, ~12 providers across primary care + a few specialties, ~60 patients, a
formulary of ~30 medications (a realistic mix of non-controlled + Schedule II–V
controlled), per-patient medication lists, and ~2 weeks of bookable schedule slots.
Scale is small enough to commit to the repo and to eyeball, large enough to exercise
matching/availability logic.

---

*These assumptions implement the constraints in `COMPLIANCE.md` and `AGENT_POLICY.md`
for a synthetic-data reference system. They are engineering decisions, not legal or
clinical advice.*
