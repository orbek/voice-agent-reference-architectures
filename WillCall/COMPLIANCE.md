# COMPLIANCE.md — Regulatory Framework

**Project:** WillCall (event-ticketing voice agent — reference architecture)
**Status:** Educational / portfolio reference. **Runs on synthetic data; payment references are tokens only.**
**Last grounded:** mid-2026.

> ⚠️ **Not legal advice.** This is an engineering-facing summary of the regulation that *shapes the architecture*. Payment, consumer-protection, and ticketing rules change and vary by state. A real deployment requires a Qualified Security Assessor (QSA) for PCI, qualified counsel, and a formal compliance program. Do not process real cardholder data, connect a real payment processor, or take real money on the strength of this document.

---

## 0. Why this document exists

A ticketing voice agent touches **money** (card payments), **price representations** (legally regulated), and **customer accounts** (fraud surface). Each of those is a distinct regulatory regime, and each shapes a design decision in `ARCHITECTURE.md`. The single most important architectural consequence: **keep cardholder data out of the AI environment entirely.** Read this before defending any design choice.

---

## 1. PCI DSS — the dominant constraint

The **Payment Card Industry Data Security Standard** applies to any organization that stores, processes, or transmits cardholder data. There is **no exemption for telephone channels** — if you take card payments by phone, PCI applies.

### 1.1 The scope trap (why the agent must never touch a card)

- **Anything that can see or hear the Primary Account Number (PAN) is in scope.** In a contact center that means the agent, the network, the CRM, the agent's screen, the call recording, the QA tooling, and any storage. For an **AI voice agent**, the model itself "hearing" the card number pulls the **LLM, the transcript store, the model provider, and the logs** into the cardholder data environment (CDE). That is a catastrophic scope expansion.
- **Sensitive Authentication Data** (e.g. CVV/CVC) may **never be stored** after authorization under any circumstances.

### 1.2 PCI DSS 4.0.1 (current standard)

- **PCI DSS 4.0.1 has been mandatory since March 31, 2025.** The bar for "compliant" rose meaningfully versus 3.2.1.
- Relevant changes: **MFA mandatory for all access to the CDE** (no exceptions for remote or third-party agents), stricter **network segmentation**, and a hard look at **call-recording treatment**.
- **"Pause-and-resume" recording is effectively obsolete** under 4.0.1. Because it depends on a control that an assessor must assume fails some of the time, it pulls the recording platform, storage, QA tooling, and every operator who touches a file into scope. Do not rely on it.

### 1.3 Descoping — the architectural lever

- **Descoping** means getting card data completely out of your environment so it never touches your systems. The accepted patterns are **DTMF masking/suppression** (the customer keys the card on their phone keypad, bypassing the agent's ears and the recording) and **channel separation** (the card audio path is split off entirely), ideally delegated to a **PCI-validated payment provider** that handles capture and attestation.
- The payoff is concrete: descoping is what moves a merchant from **SAQ D (≈329 controls)** to **SAQ A (≈22 controls)**, shrinking the audit, the penetration-test surface, and the annual review.
- **Design stance (ADR-0002):** at the payment step the agent **transfers to a descoped capture path** and receives back only a **token**. The PAN never enters the agent's audio, transcript, network, or logs. The `payment/` boundary in this repo simulates this with synthetic tokens; a real deploy delegates to a validated provider.

### 1.4 Card-on-file (subscriptions)

- Season-subscription renewals require a stored payment credential. **Store tokens, never the PAN.** Tokenization keeps the renewal flow out of CDE scope. CVV is never stored.

---

## 2. FTC Rule on Unfair or Deceptive Fees — all-in pricing

The **FTC's Rule on Unfair or Deceptive Fees (16 C.F.R. Part 464)** took effect **May 12, 2025** and directly governs how the agent may **quote prices**.

- It prohibits **bait-and-switch / "drip" pricing**. A covered business must disclose the **total price** — defined as the maximum total of all mandatory fees and charges a consumer must pay — **clearly, conspicuously, and most prominently**, and must distinguish mandatory from optional charges and disclose when fees are imposed by a third party.
- It applies to **any business selling live-event tickets**, including resellers, third-party platforms, and the **secondary market** — with **no exemptions** for size, nonprofit status, or tribal entities.
- Enforcement is real: civil penalties exceed **$50,000 per violation** (inflation-indexed), and a major resale platform agreed to **$10 million** in consumer redress over exactly this kind of fee-hiding.

**Design stance (ADR-0004):** route every quote through a single all-in price calculator (`agent/pricing.py`) that returns the total including all mandatory fees. The agent has **no path** to quote a base price and add fees later. Compliance is structural, not prompt-dependent. The all-in rule applies to **resale/exchange** quotes too.

---

## 3. Call recording & wiretap consent

- **Federal baseline:** one-party consent (18 U.S.C. § 2511).
- **State overlay:** roughly a dozen states plus DC require **all-party consent** (e.g. California, Florida, Pennsylvania, Washington, and others — verify the current set per state).
- **Interstate calls:** the **strictest applicable law governs**, so a national ticketing line cannot assume one-party.
- **PCI overlay:** even where recording is permitted, you must **not record the payment leg** — which is naturally satisfied by the descoped capture path (the agent isn't on that audio).

**Design stance:** open every call with a recording + automated-assistant disclosure; proceed on informed continuation; route to a human if the caller objects. The descope handles the payment-leg recording problem for free.

---

## 4. BOTS Act — anti-bot ticket purchasing

The **Better Online Ticket Sales (BOTS) Act of 2016** prohibits circumventing access controls or purchase limits to acquire event tickets in bulk for resale.

- **Design stance:** the agent must respect per-account/per-event purchase limits and must never be usable to circumvent them. Bulk or automated-looking purchase patterns are an anomaly that escalates. Don't build a feature that helps a caller evade ticket limits.

---

## 5. Auto-renewal / negative-option (subscriptions)

Season-ticket and membership renewals are **negative-option** offers (they renew unless cancelled), governed by the federal **Restore Online Shoppers' Confidence Act (ROSCA)** and a growing set of **state automatic-renewal laws** (e.g. California's). These generally require **clear up-front disclosure of renewal terms** and a **simple cancellation path**.

- The FTC's federal "click-to-cancel" Negative Option Rule amendments have had a **contested legal path**, so rely on the **durable principles** (clear disclosure + easy cancellation) rather than any single federal rule, and verify the current landscape with counsel.
- **Design stance (ADR-0007):** the agent discloses renewal terms clearly and **honors cancellation simply** — no retention dark-patterns, no obligatory "let me transfer you to retention," no friction loops. Cancellation success is an eval metric.

---

## 6. Refunds, exchanges & deceptive practices

- Refund/exchange entitlements come from the **event's published policy** plus applicable **state consumer-protection law**; **Section 5 of the FTC Act** broadly prohibits unfair or deceptive practices.
- **Design stance:** the agent processes refunds/exchanges **only within the published policy** and **escalates disputes and exceptions** to a human. It never invents or misrepresents a policy.

---

## 7. Accessibility & language access

- **ADA** effective-communication obligations apply, and **accessible-seating requests are a real, common call type** — handle them as a first-class flow, not an afterthought.
- Provide a clear path to a human and TTY/relay support; only offer a language whose STT/TTS quality you've validated.

---

## 8. Customer data / privacy

- Customer PII (names, contact info, order history) is governed by **state privacy laws** (e.g. CCPA/CPRA and similar). Apply data minimization, encryption, access control, and retention limits.
- **Design stance:** verify identity before disclosing account/order details; collect the minimum needed; never write PII (or, obviously, card data) into application logs or telemetry.

---

## 9. Fraud & account security

- Ticket **transfer/resale** is a prime fraud and account-takeover vector. A wrong transfer is a stolen ticket and a likely chargeback.
- **Design stance (ADR-0006):** verify account ownership before disclosing order details and verify **ticket ownership** before any transfer/reassignment; weight false-accept errors heavily; escalate anomalies (mismatched details, repeated failures, unusual volume).

---

## 10. Operational attestations & data handling

- **PCI:** target **SAQ A** by keeping card data out of scope; a real deploy needs a **QSA** and provider attestations (AOC). **SOC 2 Type II** is the expected operational security attestation.
- **Controls:** encryption at rest and in transit, MFA on any system in/adjacent to the CDE, audit logging, least privilege, defined retention.
- **Transcripts:** redact PAN/PII before storage (`postcall/redact.py`); never log card or PII; recordings (where lawful) exclude the payment leg.

---

## 11. Compliance checklist (engineering-facing)

- [ ] The agent never captures, repeats, stores, or transmits a PAN; payment is delegated to a descoped capture path returning a token.
- [ ] `pan_scan.py` proves zero card numbers across all transcripts and logs (release-blocking).
- [ ] Every quote is an **all-in total** including all mandatory fees, via the single `pricing.py` calculator (incl. resale/exchange).
- [ ] Recording + automated-assistant disclosure on every call; payment leg never recorded.
- [ ] Account ownership verified before disclosing order details; ticket ownership verified before transfer.
- [ ] Purchase limits respected; bulk/circumvention patterns escalate (BOTS).
- [ ] Subscription renewal terms disclosed; cancellation honored simply with no friction loops.
- [ ] Refunds/exchanges within published policy only; disputes escalate.
- [ ] Accessible-seating and TTY/relay paths supported.
- [ ] Encryption, MFA, segmentation, audit logging; no card/PII in logs.
- [ ] Synthetic data only; payment references are tokens; no real processor connected.

---

*CFR/statute references above are to public law and are provided for engineering orientation. Verify currency and applicability with a QSA and counsel before any real deployment.*
