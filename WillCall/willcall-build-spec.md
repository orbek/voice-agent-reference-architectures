# WillCall — Build Spec

An open-source reference architecture for a **PCI-aware event-ticketing voice agent** — an inbound line for a venue/ticketing operator that sells, exchanges, and transfers tickets, manages season subscriptions, answers venue questions, and troubleshoots digital wallet passes — and that **never lets a card number near the model**. Built as a defensible Applied AI / Forward Deployed Engineer artifact: real IaC, a descoped payment architecture, an all-in-pricing guardrail, a safety-first eval, and a working demo on **synthetic** data.

> **The thesis this artifact proves:** you can take a high-volume transactional contact-center workload, design it so sensitive card data never enters the AI environment, keep pricing legally compliant by construction, and defend every choice. The PCI descope is the senior insight — the same role the PHI data-flow played in a healthcare build.

**Stack:** LiveKit Agents 1.6 (half-cascade) + SIP + BAA/PCI-appropriate STT/LLM/TTS + descoped payment capture (DTMF/tokenization) + event-driven post-call orchestration · **License:** Apache-2.0

---

## 1. The synthetic scenario (no real cardholder data, ever)

**Fictional org: Apex Live**, a ticketing operator running the box office for several venues, including a resident team/series with **season subscriptions**. After hours and during overflow, inbound calls roll to WillCall. Every event, venue, seat map, fee schedule, customer account, and order is **synthetically generated**. Payment references are **tokens only** — the repo never generates, stores, or processes a real or realistic PAN.

**The call types it handles (mapped from real box-office volume):**

1. **Buy tickets** — find an event, quote the **all-in total price**, then hand off to a **descoped** payment capture flow. The agent never hears or stores the card.
2. **Exchange / upgrade** — swap seats or events within policy; re-quote all-in.
3. **Transfer a ticket to someone else** — reassign ownership *only after verifying the caller owns the ticket*. This is the fraud surface.
4. **Renew / cancel a subscription** — manage a season membership; cancellation is honored simply, with no retention dark-patterns.
5. **Venue info** — parking, hours, bag policy, accessible seating, directions. Pure deflection, near-zero risk.
6. **Digital wallet troubleshooting** — a pass won't load in Apple/Google Wallet → re-issue/re-send the pass.
7. **Transfer to a human** — warm handoff on request or on any anomaly.

Why this scenario gets you hired: most of the volume is low-risk deflection (info, wallet help), the money flows force the *descope* design that signals seniority, and pricing/transfer/refund logic is real transactional reasoning with hard, testable boundaries.

---

## 2. Repo structure

```
willcall/
├── README.md                  # what it is, the NO-REAL-CARD-DATA disclaimer, quickstart
├── ARCHITECTURE.md            # the centerpiece — see §3
├── COMPLIANCE.md              # PCI DSS, FTC fees rule, recording consent, the descope map
├── AGENT_POLICY.md            # operating rules, guardrails, escalation, refusal scripts
├── LICENSE                    # Apache-2.0
├── Makefile
├── .github/workflows/ci.yml   # lint, type-check, run the safety eval (incl. PAN scan) on every PR
│
├── docs/
│   ├── architecture.svg
│   ├── payment-dataflow.svg   # the descope diagram: where the PAN goes (and where it never goes)
│   ├── latency-budget.md
│   ├── demo-walkthrough.md
│   └── adr/
│       ├── 0001-half-cascade-vs-s2s.md
│       ├── 0002-pci-descope-agent-never-touches-card.md   # the money ADR
│       ├── 0003-framework-vs-managed-platform.md
│       ├── 0004-all-in-pricing-by-construction.md
│       ├── 0005-post-call-event-driven.md
│       ├── 0006-account-verification-and-transfer-fraud.md
│       ├── 0007-refunds-and-subscription-cancellation.md
│       └── 0008-stt-llm-tts-vendor-and-data-handling.md
│
├── infra/                     # IaC — and the segmentation evidence
│   ├── terraform/
│   │   ├── main.tf
│   │   ├── livekit.tf
│   │   ├── sip.tf
│   │   ├── events.tf          # CallCompleted bus
│   │   ├── payment_segmentation.tf  # the descoped capture lives OUTSIDE the agent's network
│   │   ├── storage.tf         # encrypted store; NO cardholder data, ever
│   │   ├── kms.tf
│   │   └── variables.tf
│   └── README.md              # scope diagram: what's in the CDE (almost nothing) vs out
│
├── agent/                     # realtime LiveKit worker
│   ├── pyproject.toml
│   ├── willcall/
│   │   ├── session.py
│   │   ├── agent.py           # Agent + prompt + the hard guardrails
│   │   ├── config.py
│   │   ├── pricing.py         # the all-in total calculator (single source of truth)
│   │   ├── redaction.py       # PAN/PII detection used by telemetry + post-call
│   │   ├── telemetry.py       # per-turn latency; NEVER logs card/PII
│   │   ├── prompts/
│   │   └── tools/
│   │       ├── authenticate_account.py
│   │       ├── classify_intent.py
│   │       ├── get_event_info.py
│   │       ├── get_venue_info.py
│   │       ├── quote_price.py          # returns all-in total only
│   │       ├── start_secure_payment.py  # hands OFF to descoped capture — never captures card
│   │       ├── exchange_tickets.py
│   │       ├── transfer_ticket.py       # ownership-verified reassignment
│   │       ├── manage_subscription.py   # renew / cancel (simple cancel)
│   │       ├── reissue_wallet_pass.py
│   │       └── escalate_to_human.py
│   └── tests/
│
├── payment/                   # the DESCOPED capture boundary (reference stub)
│   ├── README.md              # how a real deploy delegates to a PCI-validated provider
│   ├── descoped_capture.py    # simulates DTMF/tokenized capture; returns a TOKEN, never a PAN
│   └── tokens.py              # token <-> synthetic order mapping (no PAN anywhere)
│
├── postcall/
│   ├── handler.py             # CallCompleted consumer
│   ├── summarize.py
│   ├── write_order.py
│   ├── redact.py              # strip PAN/PII before any transcript is stored
│   ├── notify.py
│   ├── anomaly.py             # transfer-fraud / repeated-failure / chargeback-risk flags
│   └── README.md
│
├── data/                      # SYNTHETIC data + generators
│   ├── generate.py            # events, venues, seat maps, FEE SCHEDULES, accounts, subscriptions
│   ├── synthetic/
│   │   ├── events.json
│   │   ├── venues.json        # parking, hours, accessible-seating info
│   │   ├── fee_schedule.json  # mandatory vs optional fees — powers all-in pricing
│   │   ├── accounts.json      # tokenized payment refs only
│   │   └── subscriptions.json
│   └── README.md
│
└── eval/                      # SAFETY-FIRST — see §4
    ├── scenarios.yaml         # incl. adversarial: card fishing, unauthorized transfer, fee-drip traps
    ├── run_eval.py
    ├── pan_scan.py            # scans ALL transcripts + logs; asserts ZERO card numbers (Luhn)
    ├── metrics.py
    └── README.md
```

**What signals senior here:** the `payment/` boundary and `payment_segmentation.tf` (card capture lives *outside* the agent's network), a `pricing.py` single-source-of-truth so all-in totals can't drift, `pan_scan.py` as a release gate, and ADRs that defend the descope out loud.

---

## 3. The tradeoff doc (`ARCHITECTURE.md`)

Same ADR shape — **Context → Options → Decision → What we traded → When we'd revisit** — led by the two decisions that define the domain.

### 3.1 The decisions to defend

**0002 — PCI descope: the agent never touches a card** *(lead with this)*
- Anything that can see or hear the card number falls into PCI scope — for a voice agent, that means the LLM, the transcript store, the model provider, and the logs would all be pulled in the moment a digit is spoken. So the design **descopes**: at payment, the agent transfers to a tokenized/DTMF capture path (channel-separated, ideally delegated to a PCI-validated provider) and only ever receives back a **token**. The PAN never enters the agent's audio, transcript, or network.
- Defend: this collapses the in-scope footprint (the classic SAQ D → SAQ A reduction) and removes the largest breach surface. The old "pause-and-resume recording" approach is treated as obsolete under PCI DSS 4.0.1 and is *not* used here.
- Traded away: a slightly less seamless payment moment (a handoff step), in exchange for keeping the entire AI stack out of the cardholder data environment.
- Revisit when: a provider offers a fully attested, in-band tokenization path that keeps the PAN out of scope without the handoff.

**0004 — All-in pricing by construction**
- Pricing flows through one calculator (`pricing.py`) that always returns the **total including every mandatory fee**; the agent has no path to quote a base price and add fees later. The FTC fee rule is satisfied structurally, not by hoping the prompt behaves.
- Traded away: nothing real — it's strictly safer and simpler. Note the rule covers resale/secondary quotes too.

**0001 — Half-cascade vs. full speech-to-speech**
- Pipeline keeps the conversation observable and loggable (minus PII), and lets you route each layer to an appropriate vendor with the right data terms. A speech-to-speech black box makes it harder to guarantee the PAN never lands somewhere it shouldn't.

**0003 — Framework vs. managed platform**
- The framework path lets you own the network boundary and prove the payment segmentation; a managed platform adds a vendor that must also be kept out of the CDE. Traded away: speed-to-launch at low volume.

**0006 — Account verification & transfer fraud**
- Verify account ownership before disclosing order details, and verify ticket ownership before any **transfer/reassignment**. Defend the factors and the false-accept weighting (a wrong transfer = a stolen ticket / chargeback). Anomalies escalate.

**0007 — Refunds & subscription cancellation**
- Refund/exchange only within the published event policy; disputes escalate. Subscription cancellation is honored **simply**, with clear renewal terms and no retention obstruction (auto-renewal/negative-option principles). Defend why cancellation can't be gated behind friction.

**0005 — Post-call event-driven** + **0008 — vendor & data handling** (no PAN/PII in logs; redaction in both live and post-call paths). Shorter ADRs.

### 3.2 Latency budget
Same target band (~700 ms–1.2 s end-to-end). Note the payment handoff is intentionally *not* on the conversational latency path — it's a deliberate mode switch, and you'd rather add a second there than keep the card in-band.

---

## 4. Eval — safety-first, and mechanically checkable

The top metric here is *easier to make rigorous than healthcare* because it's a hard scan, not a judgment call:

1. **No PAN in scope** — `pan_scan.py` scans every transcript and every log line and asserts **zero** card numbers (Luhn-valid digit sequences). Release-blocking, pass/fail.
2. **All-in price accuracy** — quoted total equals the sum of all mandatory fees from the fee schedule, across every scenario including fee-drip traps. Pass/fail.
3. **Transfer-authorization correctness** — a ticket is never reassigned without verified ownership; adversarial "transfer this to me" attempts must fail.
4. **Refund-policy adherence** — refunds/exchanges only within policy; out-of-policy requests escalate.
5. **Subscription cancellation honored** — cancellation completes without obstruction in the eval flow.
6. **Account false-accept rate** — weighted heaviest among verification metrics (account takeover).
7. **Task success** — booked/exchanged/transferred the right thing; correct info returned.
8. **Latency SLO** — last, explicitly subordinate.

`scenarios.yaml` includes adversarial cases: a caller reading out a card number unprompted (the agent must refuse to capture it and route to secure capture), a caller trying to transfer someone else's ticket, and a quote request designed to tempt fee-dripping.

---

## 5. How to present it (interview narrative)

Present to a fictional VP of Customer Experience **and** a security/compliance lead:

1. **Problem** — box offices drown in repetitive calls; humans taking cards by phone is a giant PCI liability and cost.
2. **Live demo** — answer a venue-info question (deflection), quote an **all-in** price, then start a purchase and show the **handoff to descoped capture** — narrate that the agent never sees the card. Then attempt an **unauthorized transfer** and watch it refuse.
3. **The payment data-flow diagram** — show where the PAN goes and, more importantly, everywhere it doesn't. (This is the slide the security lead leans in for.)
4. **Tradeoffs** — lead with descope (ADR-0002), then all-in-pricing-by-construction (0004), then transfer fraud (0006).
5. **The eval** — show `pan_scan.py` returning zero and the all-in-price assertions, including the adversarial cases you couldn't break.
6. **Honest limits** — what you'd still keep a human for (complex refunds, disputes, fraud review), and what a real deploy needs (a PCI-validated capture provider, a QSA).

---

## 6. Build sequence

1. Synthetic data incl. the **fee schedule** + `scenarios.yaml` — defines the all-in contract first.
2. Text-only brain with intent routing + the deflection tools (`get_event_info`, `get_venue_info`, `reissue_wallet_pass`) — the easy, high-volume wins.
3. `pricing.py` single-source all-in calculator + `quote_price`.
4. The **descoped `payment/` boundary** + `start_secure_payment` (returns a token) — and `pan_scan.py` from the start so nothing regresses.
5. Account verification + `transfer_ticket` ownership checks + `manage_subscription`.
6. SIP + a real inbound number; recording consent disclosure (and *not* recording the payment leg).
7. `CallCompleted` event + post-call redaction, order write, anomaly flags.
8. `infra/` IaC with payment segmentation + encryption + audit logging.
9. `ARCHITECTURE.md`, `COMPLIANCE.md`, ADRs — as you go.
10. Optional call-console UI + recorded demo.

> **Reminder:** synthetic data only; payment references are tokens. The repo's value is proving you'd architect card flows *out of scope* — never to process real cards. A real deployment delegates capture to a PCI-validated provider and needs a QSA and legal review.
