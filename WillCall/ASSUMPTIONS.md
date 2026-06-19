# ASSUMPTIONS.md — Engineering decisions made during implementation

The four source documents (`README.md`, `willcall-build-spec.md`, `AGENT_POLICY.md`,
`COMPLIANCE.md`) describe **what** WillCall is and the constraints it must satisfy, but
they intentionally leave implementation details open. This file records every concrete
assumption made while turning the spec into a working, testable system, so each choice is
defensible rather than silent.

---

## A. Runtime & operability

1. **Offline-first, dependency-light core.** The spec's stack names LiveKit Agents, SIP, and
   third-party STT/LLM/TTS. None of those can run in CI or on a reviewer's laptop without
   accounts and keys. So the **business logic** (pricing, redaction, payment boundary, tools,
   verification, post-call) is **pure Python with zero external dependencies**, and the
   conversational control flow is driven by a **deterministic, rule-based dialog engine**
   (`agent/willcall/engine.py`). This is what makes the system *operational* and the safety
   eval *mechanically reproducible* with no API keys.

2. **The LLM is the second line of defense, never the guardrail.** Per `AGENT_POLICY.md` §3,
   every hard rule is enforced in code/architecture. The deterministic engine *is* the code
   enforcement; the LiveKit + LLM wiring (`agent/willcall/agent.py`, `session.py`) is provided
   as the production integration surface and reuses the exact same tool functions and the same
   `pricing.py`. A real deploy swaps the rule engine's intent step for an LLM but keeps every
   guardrail in code. LiveKit/LLM imports are **lazy/guarded** so tests run without them.

3. **Python 3.11+** (developed on 3.12). Only the standard library is required for the agent,
   payment, postcall, and data layers. `PyYAML` is the single dependency for the eval harness
   (`eval/scenarios.yaml`). `pytest` is dev-only.

## B. Synthetic data model

4. **Fictional operator "Apex Live"** running 4 venues with a resident team ("Harbor City FC")
   carrying season subscriptions, matching the build-spec scenario.

5. **Deterministic generation.** `data/generate.py --seed N` is fully reproducible; the same
   seed yields byte-identical JSON. Default seed is `42` (README quickstart).

6. **Payment references are tokens only.** Accounts carry a `payment_token` of the form
   `tok_<hex>` that maps to *nothing resembling a card*. The generator has **no code path** that
   can emit a 13–19 digit Luhn-valid number; `eval/pan_scan.py` enforces this over the data too.

7. **Fee schedule is the pricing contract.** `data/synthetic/fee_schedule.json` distinguishes
   `mandatory` fees (service fee, facility fee, processing fee — folded into every quote) from
   `optional` add-ons (parking, insurance — never auto-added). Fees may be flat or percentage;
   `pricing.py` is the single evaluator.

8. **Seat maps** are generated per venue as sections → rows → seats with a price tier; an event
   references a venue and a per-tier base price.

## C. Pricing

9. **All-in total = base price × qty + sum(mandatory fees)**, fees evaluated in the order
   declared. Percentage fees (basis points) apply to the **ticket subtotal** (base × qty), not
   compounded on other fees — kept simple and transparent. Rounding is half-up to the nearest
   cent via `decimal.Decimal`; money is integer cents internally and only formatted at the edge.
   There is **no** function in `pricing.py` that returns a bare base price to a caller — the
   public return type (`AllInQuote`) leads with the all-in total.

10. **Resale/exchange quotes use the same calculator** (FTC rule covers secondary market), with
    an exchange producing a *delta* that is itself an all-in figure.

## D. Verification & fraud

11. **Account verification** uses two non-card factors: `order_number + email` OR a one-time
    code "sent" to the contact on file (simulated; the code is returned by the OTP issuer in the
    synthetic flow but **never** logged). Card data is never accepted as a factor.

12. **Ownership verification for transfer** requires the verified account to actually hold the
    ticket(s) being transferred. False-accept is weighted ~10× a false-reject in metrics.

13. **Failure messages are enumeration-safe**: the same generic message whether or not an
    account/order exists.

## E. Payment descope

14. **`payment/descoped_capture.py` simulates DTMF/channel-separated capture.** It accepts an
    order reference and returns a `PaymentResult` with a token + outcome. It **raises** if any
    argument contains a PAN-like sequence — encoding "the agent has no path to pass a card here."
    The agent never imports a function that accepts card digits.

## F. Post-call

15. **`CallCompleted` is an in-process event** (a dataclass put on a simple in-memory bus,
    `postcall/handler.py`). In production this is the cloud event bus from `infra/`. The handler
    runs: summarize → redact → write_order → anomaly-scan → notify. Redaction runs **before**
    anything is persisted.

## G. Eval

16. **The eval drives the deterministic engine** with scripted caller utterances per scenario and
    asserts on (a) the produced transcript, (b) tool-call outcomes, (c) emitted logs. `pan_scan.py`
    is standalone and scans *every* file under the data, transcript, and log trees. It is exit-code
    based so CI can gate on it.

17. **Latency** is reported from the engine's per-turn wall-clock plus a synthetic
    STT/LLM/TTS budget (`docs/latency-budget.md`); it is explicitly the last, subordinate metric.

## H. Infra

18. **Terraform targets are illustrative** (provider-agnostic where possible, AWS-shaped for the
    event bus/KMS/storage concretes) and are **not** wired to a real account. They exist to show
    the **segmentation evidence**: the descoped capture lives in its own network with no path from
    the agent subnet. `terraform validate`-clean is the bar, not `apply`.

## I. Scope boundaries (things intentionally NOT built)

- No real STT/LLM/TTS calls, no real SIP trunk, no real cloud resources.
- No web/call-console UI (listed "optional" in the build spec); a CLI demo
  (`python -m willcall.demo`) stands in for the live demo.
- No real payment provider integration — the boundary is a stub by design and by law.
