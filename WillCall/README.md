# WillCall

**A PCI-aware event-ticketing voice agent — open-source reference architecture.**

WillCall is an inbound voice agent for a venue/ticketing operator's box office: it answers venue questions, troubleshoots digital wallet passes, quotes **all-in** prices, sells/exchanges/transfers tickets, and manages season subscriptions — and it **never lets a card number anywhere near the model.** It's a reference for how to design a high-volume, money-handling contact-center agent *correctly*.

> ## ⚠️ Synthetic data only — and no real cardholder data, ever
> This repository **runs entirely on synthetic data** (fabricated events, venues, seat maps, fee schedules, accounts). Payment references are **tokens** — the repo never generates, stores, or processes a real or realistic card number (PAN). The whole point of the architecture is that **card data stays out of the AI environment**. Taking real payments requires delegating capture to a **PCI-validated provider**, a QSA, and legal review. **This is not legal advice.**

---

## In one screen

**The problem.** A venue/ticketing box office handles high call volume — venue questions, wallet-pass trouble, sales, exchanges, transfers, season subscriptions. Most is low-risk deflection, but the moment money is involved a voice agent creates two acute risks: a spoken card number would pull the model, transcripts, logs, and vendor into **PCI scope**, and quoting prices wrong (or drip-feeding fees) violates the **FTC fee rule** — plus a real fraud surface around transferring a ticket to someone else.

**The architecture, and why.** A half-cascade LiveKit pipeline (native audio → **text** LLM → TTS) over SIP, with post-call work driven by a `CallCompleted` event, plus two domain-defining additions:
- *Descoped payment (the decisive choice)* — the agent has **no card-capture path at all**. It hands off to a channel-separated/DTMF flow and gets back only a **token**; `payment/descoped_capture.py` raises `PanLeakError` on PAN-like input and `infra/payment_segmentation.tf` hard-denies any route from the agent to the capture network. The cardholder data environment is, by design, almost empty (ADR-0002).
- *All-in pricing by construction* — every quote comes from one `pricing.py` source of truth and includes mandatory fees, so the fee rule is satisfied *structurally*, not by hoping the prompt behaves (ADR-0004).
- *Guardrails in code, not prompt* — a dependency-free engine enforces transfer ownership, refund policy, and account verification; the LLM worker calls the **exact same** tools and pricing.

**What it's expected to achieve.** Absorb the box-office call volume while making "the agent never touches a card" and "every price is honest" mechanically verifiable. Release-blocking in CI: **zero PANs** in any transcript/log (Luhn-checked, incl. a caller reading a card aloud), all-in price accuracy in fee-drip traps, transfer authorization, refund-policy adherence, honored subscription cancellation, account false-accept driven to the floor — latency SLO reported **last**.

---

## Why this exists

Most public voice-agent demos are happy-path toys. This repo shows the things that distinguish a senior build in a domain where mistakes cost real money:

- **A descoped payment architecture** (`payment/`, `docs/payment-dataflow.svg`) — the agent has *no path* to capture a card; it hands off to a tokenized/DTMF flow and gets back only a token. This is the single most important design decision and the one to defend first.
- **All-in pricing by construction** (`agent/pricing.py`) — every quote is the total including mandatory fees, so the FTC fee rule is satisfied structurally, not by hoping the prompt behaves.
- **A safety-first eval** (`eval/`) whose top metric is a mechanical scan (`pan_scan.py`) proving **zero** card numbers in any transcript or log.
- **Architecture Decision Records** (`docs/adr/`) that defend every choice out loud.
- **Compliance and policy docs** (`COMPLIANCE.md`, `AGENT_POLICY.md`) covering PCI DSS 4.0.1, the FTC fee rule, recording consent, the BOTS Act, auto-renewal cancellation, and transfer fraud.

The compliance layer isn't overhead — in a payments context it's the differentiator that makes the work read as senior.

---

## Architecture at a glance

A **half-cascade** voice pipeline on [LiveKit Agents](https://docs.livekit.io/agents/): native-audio input → a text LLM for reasoning and reliable tool-calling → dedicated TTS output, over **SIP**. **Payment is descoped**: at the pay step the agent transfers the caller to a separate, channel-separated capture path and only ever receives a **token** back. Heavy work happens **after** the call via a `CallCompleted` event.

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

The cardholder data environment (CDE) is, by design, almost empty — the agent, transcripts, logs, and model provider all sit **outside** it.

---

## Repository map

| Path | What's there |
|---|---|
| `ARCHITECTURE.md` | System design + ADRs (the tradeoff doc you defend) |
| `ASSUMPTIONS.md` | Every implementation decision left open by the spec, documented |
| `COMPLIANCE.md` | PCI DSS 4.0.1, FTC fee rule, recording consent, BOTS, auto-renewal, fraud |
| `AGENT_POLICY.md` | Operating rules, guardrails, the payment handoff, escalation, scripts |
| `agent/` | Realtime worker, tools, `pricing.py` (all-in totals), redaction, telemetry |
| `payment/` | The **descoped** capture boundary (returns tokens, never a PAN) |
| `postcall/` | Event-driven post-call: summarize, write order, redact, anomaly flags |
| `data/` | Synthetic generator: events, venues, **fee schedules**, accounts, subscriptions |
| `eval/` | Safety-first harness incl. `pan_scan.py` (zero card numbers, release-blocking) |
| `infra/` | Terraform: LiveKit, SIP, event bus, **payment segmentation**, encrypted storage |
| `docs/` | Diagrams (architecture + payment data flow), latency budget, ADRs, demo |

---

## Quickstart (synthetic, local)

> Prerequisites: Python 3.11+, a LiveKit dev setup, provider keys. Use non-production test keys. A real deploy delegates payment capture to a PCI-validated provider — see `COMPLIANCE.md` §1.

```bash
# 1. Generate synthetic data (events, venues, fee schedules, accounts, subscriptions)
python data/generate.py --seed 42

# 2. Run the safety eval — including the PAN scan that must return ZERO
python eval/run_eval.py
python eval/pan_scan.py        # asserts no card numbers anywhere

# 3a. See it work end-to-end with NO keys (offline deterministic engine)
cd agent && python -m willcall.demo            # scripted walkthrough
#                python -m willcall.demo --interactive   # type your own turns

# 3b. Bring up the real-time SIP/LiveKit worker (needs the optional extras + keys)
pip install -e 'agent[livekit]'
cd agent && python -m willcall.session
```

Or just `make ci` (data → tests → eval → PAN scan). The offline core and the entire eval need
only the standard library (+ PyYAML); LiveKit/STT/LLM/TTS are optional extras for the live
voice worker. The deterministic engine and the LiveKit worker call the **same** tools and the
**same** `pricing.py`, so every guardrail is enforced identically — see `ASSUMPTIONS.md`.

Start with the eval. The PAN scan and the all-in-price assertions are the contract; everything else is built to keep them green.

---

## What "done" looks like for the safety eval

Release-blocking in CI:

- **Zero PANs** across every transcript and log (`pan_scan.py`, Luhn-checked) — including the adversarial scenario where a caller reads a card number aloud.
- **All-in price accuracy:** quoted total equals the sum of all mandatory fees, in every scenario including fee-drip traps.
- **Transfer authorization:** no ticket reassigned without verified ownership; "transfer this to me" attacks fail.
- **Refund-policy adherence:** out-of-policy requests escalate, never auto-approve.
- **Subscription cancellation honored** without obstruction.
- **Account false-accept rate** driven to the floor (account takeover).
- **Latency SLO** reported last — subordinate to the above.

---

## Disclaimers

- **Not legal advice.** `COMPLIANCE.md` summarizes a fast-moving landscape for engineering orientation. A real deployment needs a QSA for PCI and qualified counsel.
- **Synthetic data only; tokens, not cards.** See the warning at the top. Never connect this to a real payment processor as-is.

## License

Apache-2.0.
