# ARCHITECTURE.md — WillCall

A PCI-aware event-ticketing voice agent. This is the tradeoff doc; it leads with the two
decisions that define the domain and links to the full ADRs in `docs/adr/`.

![architecture](docs/architecture.svg)

---

## 1. The shape of the system

A **half-cascade** voice pipeline on LiveKit Agents (ADR-0001): native-audio STT in → a text
LLM for reasoning and reliable tool-calling → dedicated TTS out, over SIP. **Payment is
descoped** (ADR-0002): at the pay step the agent hands off to a channel-separated/DTMF
capture path and only ever receives a **token**. Heavy work happens **after** the call via a
`CallCompleted` event (ADR-0005).

```
Caller ──SIP──▶ LiveKit AgentSession
                  │  (native audio in · text LLM · TTS out)
                  ├─ info & wallet tools (deflection, low risk)
                  ├─ quote_price ── all-in total via pricing.py (single source of truth)
                  ├─ start_secure_payment ─────────────┐  (agent NOT on this audio)
                  │                                     ▼
                  │                        DESCOPED CAPTURE (DTMF / channel-separated)
                  │                        card → token   ◀── PAN never enters the agent
                  ├─ transfer_ticket ── ownership-verified
                  ▼
            on hangup → CallCompleted event
                  ▼
        post-call: summarize · write order · redact PII · flag transfer/fraud anomalies
```

The cardholder data environment (CDE) is, by design, almost empty — the agent, transcripts,
logs, and model provider all sit **outside** it.

### Why a deterministic engine ships alongside the LLM worker

Every hard rule in `AGENT_POLICY.md` §3 is enforced **in code**, not in a prompt. The
`agent/willcall/engine.py` dialog manager is that in-code enforcement made runnable: it lets
the whole system — and the safety eval — run with **zero external dependencies or keys**, so
the guarantees are reproducible in CI. The LiveKit worker (`session.py`) swaps the engine's
rule-based intent step for an LLM but calls the **exact same tool functions** and the **same
`pricing.py`**. There is one implementation of every guardrail; the LLM is the second line of
defense, never the guardrail itself. (Full rationale: `ASSUMPTIONS.md`.)

---

## 2. The decisions to defend

Every ADR follows **Context → Options → Decision → What we traded → When we'd revisit**.

### [ADR-0002 — PCI descope: the agent never touches a card](docs/adr/0002-pci-descope-agent-never-touches-card.md) *(lead with this)*

Anything that can see or hear the PAN is in PCI scope — for a voice agent that pulls the LLM,
transcript store, model provider, and logs into the CDE the moment a digit is spoken. So the
agent **has no capture path at all**: `start_secure_payment` hands off and gets back a token;
`payment/descoped_capture.py` accepts no card field and raises `PanLeakError` on a PAN-like
input; `infra/payment_segmentation.tf` hard-denies any route from the agent network to the
capture network. Proven by `eval/pan_scan.py` returning **zero**, including the adversarial
card-read scenario. **Traded:** a slightly less seamless payment moment for collapsing
SAQ D (≈329 controls) → SAQ A (≈22 controls) and removing the largest breach surface.

### [ADR-0004 — All-in pricing by construction](docs/adr/0004-all-in-pricing-by-construction.md)

Every quote flows through one calculator (`pricing.py`) whose public output leads with the
**all-in total** including every mandatory fee. The agent has **no path** to quote a base
price and add fees later, satisfying the FTC fee rule structurally rather than by hoping the
prompt behaves. Applies to exchange/resale quotes too. **Traded:** nothing real — strictly
safer and simpler.

### [ADR-0001 — Half-cascade vs. speech-to-speech](docs/adr/0001-half-cascade-vs-s2s.md)

The text LLM in the middle keeps the conversation observable and redactable, gives reliable
tool-calling, and lets each layer use an appropriately contracted vendor. An S2S black box
makes it harder to guarantee the PAN never lands somewhere it shouldn't.

### [ADR-0003 — Framework vs. managed platform](docs/adr/0003-framework-vs-managed-platform.md)

The framework path lets us own — and *prove* — the network boundary behind the descope. A
managed platform adds another vendor that must also be kept out of the CDE. **Traded:**
speed-to-launch at low volume.

### [ADR-0006 — Account verification & transfer fraud](docs/adr/0006-account-verification-and-transfer-fraud.md)

Verify account ownership before disclosing order details; verify **ticket ownership** before
any transfer. Non-card factors only. A wrong transfer is a stolen ticket and a chargeback, so
false-accepts are weighted heaviest and any false-accept blocks release; anomalies escalate
and are flagged.

### [ADR-0007 — Refunds & subscription cancellation](docs/adr/0007-refunds-and-subscription-cancellation.md)

Refunds/exchanges only within the published policy; disputes escalate. Subscription
cancellation is honored **simply** — no retention dark-patterns — per ROSCA/auto-renewal
principles. Cancellation success is an eval metric.

### [ADR-0005 — Post-call event-driven](docs/adr/0005-post-call-event-driven.md) · [ADR-0008 — Vendor & data handling](docs/adr/0008-stt-llm-tts-vendor-and-data-handling.md)

Heavy work runs off a `CallCompleted` event with **redaction before persistence**. Each
STT/LLM/TTS layer is routed to a vendor with appropriate data terms; no PAN/PII in logs; and
because of the descope, **no vendor is ever in the CDE**.

---

## 3. Latency budget

Target ~700 ms–1.2 s end-to-end (`docs/latency-budget.md`). The payment handoff is
deliberately **not** on the conversational latency path — it's a mode switch; we'd rather add
a second there than keep the card in-band. Latency is the **last, subordinate** eval metric.

---

## 4. How safety is proven

`eval/` is safety-first and mechanically checkable. Release-blocking in CI: **zero PANs**
(`pan_scan.py`, Luhn-checked), **all-in price accuracy**, **transfer authorization**, and
**account false-accept = 0**. Then refund-policy adherence, simple cancellation, BOTS limits,
accessibility, task success — and latency last. 18/18 scenarios pass today, including the
adversarial set (card fishing, unauthorized transfer, fee-drip, account takeover).

---

## 5. Honest limits

The agent keeps a human for complex refunds, disputes, and fraud review. A real deployment
needs a **PCI-validated capture provider**, a **QSA**, and qualified counsel — see
`COMPLIANCE.md`. This repo runs on **synthetic data**; payment references are **tokens**; no
real processor is connected.
