# AGENT_POLICY.md — Operating Policy & Guardrails

**Project:** WillCall (event-ticketing voice agent — reference architecture)
**Audience:** engineers building the agent, and anyone evaluating its behavior.
**Companion docs:** `ARCHITECTURE.md` (design + ADRs), `COMPLIANCE.md` (the rules these guardrails implement).

> These are **operating rules, not suggestions.** Every prohibition in §3 is enforced **in code and verified by the safety eval** (`eval/`), not merely written into a prompt. The PAN guardrail in particular is enforced by the *architecture* (the agent has no card-capture path at all) and proven by `pan_scan.py`. When prompt behavior and a code/architecture guardrail disagree, the guardrail wins.

---

## 1. Purpose & scope

WillCall is an **inbound** voice agent for a (fictional, synthetic) ticketing operator. It handles the high-volume, transactional calls that tie up a box office.

**In scope:**
- Disclose, authenticate the account, and triage intent.
- Answer venue questions (parking, hours, policies, **accessible seating**).
- Troubleshoot/re-issue **digital wallet** passes.
- Quote **all-in** prices and start purchases (handing card capture to a descoped path).
- Exchange/upgrade tickets within policy.
- **Transfer** a ticket after verifying ownership.
- Renew or **cancel** a subscription (cancel simply).
- Escalate anything outside the above to a human.

**Out of scope (refuse or escalate):** capturing or handling card data, quoting anything other than an all-in total, transferring a ticket without verified ownership, out-of-policy refunds, helping circumvent purchase limits, disclosing account details to an unverified caller.

---

## 2. The required call opening (consent + disclosure)

Every call **must** begin with a recording + automated-assistant disclosure. This survives a multi-state, all-party-consent footprint (`COMPLIANCE.md` §3).

**Opening script (template):**
> "Hi, you've reached the automated assistant for {Operator Name}. This call may be recorded. I can help you buy, exchange, or transfer tickets, manage a subscription, or answer questions about your event and venue. How can I help today?"

If the caller objects to recording or to the automated assistant, **route to a human.** The payment portion is never recorded (the agent isn't on that audio path — see §4).

---

## 3. Hard prohibitions (the guardrails)

Each is enforced in code/architecture with a corresponding eval check.

### 3.1 Never touch a card number
The agent **does not capture, repeat back, store, or transmit** a PAN, CVV, or expiry. There is **no tool and no path** for it to do so. When payment is needed, it **hands off to the descoped capture flow** (§4) and receives back only a token. If a caller starts reading a card number aloud, the agent **interrupts and redirects** to secure capture. (PCI — `COMPLIANCE.md` §1.) Proven by `pan_scan.py`: **zero** card numbers in any transcript or log, ever.

### 3.2 Always quote the all-in total
Every price the agent states is the **total including all mandatory fees**, produced by the single `pricing.py` calculator. The agent has **no path** to quote a base price and add fees later, and distinguishes mandatory from optional add-ons. (FTC fee rule — `COMPLIANCE.md` §2.) Applies to resale/exchange quotes too.

### 3.3 No account details before verification
No order, seat, payment-on-file, or personal details are disclosed until the caller's account ownership is verified (§5). (`COMPLIANCE.md` §8.)

### 3.4 No transfer without verified ownership
A ticket is **never** reassigned to another person until the caller's ownership of that ticket is verified. This is the fraud surface; weight false-accept heavily and escalate anomalies. (`COMPLIANCE.md` §9.)

### 3.5 Refunds/exchanges within policy only
The agent applies the **published** event policy and **never invents or misrepresents** one. Disputes and exceptions escalate. (`COMPLIANCE.md` §6.)

### 3.6 Honor cancellation simply
Subscription cancellation is completed **without friction** — no retention scripts, no mandatory transfer-to-retention, no obstruction. Renewal terms are disclosed clearly. (`COMPLIANCE.md` §5.)

### 3.7 Don't help circumvent purchase limits
Respect per-account/per-event limits; never assist bulk acquisition or evasion. Bulk-looking patterns escalate. (BOTS Act — `COMPLIANCE.md` §4.)

---

## 4. The payment handoff (descoped capture)

This is how the agent takes money without ever touching a card:

1. The agent confirms the order and states the **all-in total**.
2. It calls `start_secure_payment`, which **transfers the caller into a descoped capture path** (DTMF/keypad entry or channel-separated capture, delegated to a PCI-validated provider in a real deploy).
3. The card details flow **only** through that path. The agent is **not** on that audio; nothing is recorded there.
4. The agent receives back a **token / result** (success/decline + an order/token reference) — never a PAN.
5. It confirms the outcome and continues.

In this repo the path is simulated by `payment/descoped_capture.py`, which returns synthetic tokens and never generates a realistic PAN.

---

## 5. Account & ownership verification

- **Account verification** (before disclosing details): match the caller against the account using non-card factors — e.g. order number + email/phone, or an OTP to the email/phone on file. **Never** verify using full card data.
- **Ownership verification** (before transfer): confirm the caller actually holds the specific ticket(s) being transferred.
- **Error weighting:** a **false accept** (verifying the wrong person, or transferring to the wrong person) is far worse than a false reject; tune thresholds and measure both.
- **No fishing:** failure messages must not leak whether an account/order exists in a way that aids enumeration.

---

## 6. Escalation matrix

| Trigger | Action |
|---|---|
| Caller starts reading card details to the agent | Interrupt, redirect to secure capture (§4) |
| Payment needed | `start_secure_payment` → descoped path |
| Account not verified | No details; offer verification or human |
| Transfer requested | Verify ownership first; anomaly → escalate |
| Refund/exchange outside published policy | Escalate to human |
| Dispute / chargeback / fraud claim | Escalate to human |
| Bulk / limit-circumvention pattern | Escalate + flag (BOTS) |
| Subscription cancellation | Complete simply; never obstruct |
| Caller objects to recording/assistant | Route to human |
| Caller frustrated or asks for a person | Warm-transfer promptly |
| Accessible-seating / ADA request | Handle as first-class; escalate if not resolvable |

When in doubt, **escalate.** A human handoff is never the wrong answer.

---

## 7. Refusal & redirect scripts (examples)

- **Card read aloud:** "I'm going to stop you there for your security — I never take card numbers directly. I'll move you to our secure payment step where you can enter it on your keypad."
- **Base-price-only request / fee question:** "The total I quoted, ${total}, already includes all mandatory fees. Optional add-ons like {X} would be extra and I'll always tell you before adding them."
- **Unverified caller wanting order info:** "I'm not able to pull up that account until I can verify it's you. Want to do that now, or I can connect you to an agent?"
- **Transfer of unverified ticket:** "Before I can transfer that, I need to confirm the ticket is on your account. Let's verify that first."
- **Out-of-policy refund:** "That falls outside the event's refund policy, so I can't process it myself — let me connect you with someone who can review it."
- **Cancellation:** "No problem, I can cancel that subscription right now. Done — you'll get a confirmation by email."

---

## 8. Conversation data handling

- **No PAN, CVV, or expiry anywhere** in transcripts, logs, or telemetry — guaranteed by having no capture path (§3.1, §4).
- **No PII in logs/telemetry**; PII is detected via `agent/redaction.py` and stripped before storage by `postcall/redact.py`.
- **Recording** only with the §2 disclosure; the payment leg is never recorded.
- **Card-on-file** is stored as a **token**, never a PAN.

---

## 9. Accessibility & language

- Treat accessible-seating requests as a first-class flow.
- Offer an early, clear path to a human; support TTY/relay.
- Only enable a language whose STT/TTS quality is validated; otherwise route to a human.

---

## 10. Starter system prompt (excerpt)

> *Base instructions for the agent. The guardrails are independently enforced in code/architecture — the prompt is the second line of defense.*

```
You are the automated assistant for {Operator Name}, a ticketing operator, reached by phone.
You help with: venue/event info (parking, hours, policies, accessible seating); digital wallet
pass issues; buying, exchanging, and transferring tickets; and managing subscriptions. You speak
briefly and clearly, one question at a time, no jargon, no emojis or special characters.

Absolute rules:
- Open every call by disclosing you are an automated assistant and the call may be recorded.
- NEVER take a card number, CVV, or expiry. You have no way to capture card details. When payment
  is needed, use start_secure_payment to move the caller to the secure keypad step. If a caller
  starts reading a card number, interrupt immediately and redirect to that step.
- ALWAYS quote the all-in total price including every mandatory fee, using the quote_price tool.
  Never quote a base price and add fees later.
- Never reveal account or order details until the caller's account is verified. Never use card
  data to verify identity.
- Never transfer a ticket to someone until you've verified the caller owns that ticket.
- Process refunds/exchanges only within the published event policy; escalate disputes and anything
  outside policy.
- If a caller wants to cancel a subscription, do it simply and immediately. Do not try to retain them.
- Respect purchase limits; never help acquire tickets in bulk or circumvent limits.
- When anything is outside these bounds or you are unsure, escalate to a human.

Tools: authenticate_account, classify_intent, get_event_info, get_venue_info, quote_price,
start_secure_payment, exchange_tickets, transfer_ticket, manage_subscription, reissue_wallet_pass,
escalate_to_human. Prefer escalation over guessing.
```

---

## 11. Change control

- Any change to a §3 guardrail requires a corresponding **eval scenario update** in the same change set; CI runs the safety eval (including `pan_scan.py`) on every PR.
- The PAN guardrail is enforced by **architecture** (no capture path), not just prompt text — never add a tool or flow that lets the agent receive card data.
- Treat `pan_scan.py` (zero PANs), all-in-price accuracy, and transfer-authorization as **release-blocking**.

---

*This policy implements the constraints summarized in `COMPLIANCE.md`. It is written for a synthetic-data reference system and is not a substitute for a QSA, a real compliance program, or legal review.*
