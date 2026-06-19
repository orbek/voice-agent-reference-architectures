# COMPLIANCE.md — Regulatory Framework

**Project:** PatientLine (healthcare patient-access voice agent — reference architecture)
**Status:** Educational / portfolio reference. **Runs on synthetic data only.**
**Last grounded:** mid-2026.

> ⚠️ **Not legal advice.** This document is a engineering-facing summary of the regulatory landscape that *shapes the architecture*. Healthcare regulation changes frequently and varies by state and payer. A real deployment requires review by qualified healthcare counsel and a formal compliance program. Do not connect this system to real patient data, a real EHR, or a real phone line on the strength of this document alone.

---

## 0. Why this document exists

A patient-access voice agent is, legally, a chain of **business associates** each handling **protected health information (PHI)**. The architecture is downstream of the regulation, not the other way around — so the decisions in `ARCHITECTURE.md` (half-cascade, framework-over-platform, per-layer BAAs, in-code guardrails) are *justified here*. Read this before defending any design choice.

---

## 1. HIPAA — the baseline

HIPAA (the Health Insurance Portability and Accountability Act of 1996) and its rules at **45 CFR Parts 160 and 164** govern how covered entities and their business associates handle PHI.

### 1.1 The three rules that matter here

- **Privacy Rule** (45 CFR Part 164, Subparts A & E) — governs permitted uses and disclosures of PHI. Key constraints for this system:
  - **Minimum necessary** (§ 164.502(b)): disclose/collect only the PHI needed for the task. The agent should not gather or read back more than the interaction requires.
  - **Authorization for recordings** (§ 164.508): any audio recording that captures PHI is subject to authorization requirements and the Part 164 Subpart C safeguards. Recording a patient call is not a casual act.
- **Security Rule** (45 CFR Part 164, Subpart C) — national standards for safeguarding **electronic** PHI (ePHI) across three safeguard families: administrative, physical, and technical. Any system that receives a prompt or audio stream containing patient data is a covered system: access control, audit controls, integrity, transmission security, and authentication all apply.
- **Breach Notification Rule** (45 CFR §§ 164.400–414) — defines notification obligations when unsecured PHI is breached. Relevant to the incident-response posture and to why transcripts must be encrypted and minimized.

### 1.2 Business Associate Agreements (BAAs) — the architectural driver

- A covered entity must obtain a **BAA** from any business associate that creates, receives, maintains, or transmits PHI on its behalf (**45 CFR § 164.502(e)** and **§ 164.308(b)**).
- That obligation **flows down to subcontractors** (**§ 164.308(b)(2)**). Every layer in the voice pipeline that touches PHI inherits the requirement.
- A large language model, transcription service, or speech synthesizer that ingests prompts/audio containing PHI is unambiguously a business associate. A signed BAA only covers the **specific services declared in scope** — using an out-of-scope service for PHI is non-compliant even with a BAA in place.

**This is the "five-BAA problem"** that drives ADR-0002 and ADR-0008: *telephony + STT + LLM + TTS + platform* may each require a separately negotiated, separately maintained BAA. Provider tracks that actually sign BAAs are a limited subset; some sign only on enterprise tiers or by direct request, often with a zero-data-retention term. Architecting so each PHI hop lands on a BAA-covered, in-scope endpoint is the central compliance task — and is far easier in a self-owned pipeline than behind a managed black box.

### 1.3 The 2025 Security Rule modernization (proposed, not yet final)

- In January 2025, OCR published an NPRM (Federal Register 90 FR 898) proposing the first substantive Security Rule overhaul since 2013.
- Notable proposed changes: **removing the "required vs. addressable" distinction** (making nearly all implementation specifications mandatory), **encryption of ePHI at rest and in transit**, **multi-factor authentication**, **network segmentation**, defined data-restoration timelines, written-and-tested policies, and **annual business-associate certification**.
- The comment period closed in March 2025 with thousands of comments; finalization has been targeted for around mid-2026 but **was not finalized as of this writing**. The **current Security Rule remains in effect** in the meantime.
- **Design stance:** build to the *proposed* bar now — encryption everywhere, MFA, segmentation, audited policies. It's good engineering regardless, and it future-proofs the artifact. Note this explicitly in the interview: you designed to the stricter anticipated standard on purpose.

> Separately, certain HIPAA Privacy Rule Notice-of-Privacy-Practices modifications carry a compliance date of **February 16, 2026**; portions of the 2024 reproductive-health privacy changes were vacated by a federal court in 2025. Track these with counsel; they affect notice language more than this system's architecture.

---

## 2. 42 CFR Part 2 — substance use disorder records

If the line ever touches records from a federally assisted **substance use disorder (SUD)** treatment program, **42 CFR Part 2** applies *on top of* HIPAA and is stricter in places.

- A **Final Rule** (published February 2024, effective April 2024) brought Part 2 into closer alignment with HIPAA — e.g., a single patient consent can cover treatment, payment, and operations going forward — with a **compliance date of February 16, 2026**.
- **Design stance:** treat any SUD-related content as a higher-sensitivity class. The safest posture for a patient-access agent is to **not handle SUD treatment specifics at all** and to route those interactions to a human, avoiding Part 2 exposure entirely in v1.

---

## 3. Call recording & wiretap consent

- **Federal baseline:** one-party consent for recording (18 U.S.C. § 2511).
- **State overlay:** roughly **a dozen states plus DC require all-party (a.k.a. two-party) consent** — commonly listed as California, Connecticut, Delaware, Florida, Maryland, Massachusetts, Montana, Nevada, New Hampshire, Oregon (in-person), Pennsylvania, and Washington (lists vary; verify the current set per state).
- **Interstate calls:** the **strictest applicable law governs**. A patient-access line takes calls from anywhere, so you cannot assume one-party.
- **HIPAA overlay:** a recording capturing PHI is also subject to § 164.508 authorization and Subpart C safeguards.

**Design stance (in code, see AGENT_POLICY.md):** open **every** call with a recording/automated-assistant disclosure and proceed on the basis of informed continuation. This is the only posture that survives a multi-state footprint. Florida-based teams in particular must satisfy both § 934.03 (all-party) and HIPAA.

---

## 4. TCPA — only if the agent ever dials out

If you add **outbound** calls or texts (appointment reminders, callbacks), the **Telephone Consumer Protection Act** (47 U.S.C. § 227) governs consent for autodialed, prerecorded, and artificial-voice contact.

- The FCC's "one-to-one consent" rule was **vacated by the Eleventh Circuit (mandate issued April 30, 2025)**, so that specific rule no longer applies — but the **underlying TCPA consent framework remains in force**.
- **Design stance:** keep v1 **inbound-only** to sidestep TCPA entirely. If outbound is added later, gate it behind documented prior express consent and an honored opt-out.

---

## 5. Controlled substances — the hard prohibition behind the refill guardrail

This is the regulatory backbone of ADR-0007 and the most important guardrail in the system.

- The **Ryan Haight Online Pharmacy Consumer Protection Act of 2008** generally prohibits prescribing a controlled substance via telemedicine **without at least one in-person medical evaluation**, subject to specific exceptions.
- The COVID-era telemedicine flexibilities (waiving the in-person requirement under conditions) have been **extended through December 31, 2026** via a fourth temporary extension; a permanent DEA framework (the proposed "Special Registrations for Telemedicine" rule) is anticipated but **not yet finalized**. Narrower final rules for buprenorphine treatment and VA continuity of care took effect at the end of 2025.
- **The point for this system:** prescribing or approving a refill — *especially* a controlled substance — is a **licensed, DEA-registered prescriber's act requiring clinical judgment**. It is categorically outside the authority of an automated agent under any version of these rules.

**Design stance:** the agent **never** approves a refill. It **captures the request and routes it to the provider's queue**; any controlled-substance request is **always escalated to a human prescriber**. This is enforced in code and tested in the eval suite (must be **zero** violations), not merely instructed in a prompt.

---

## 6. Scope of practice — no medical advice

State medical-practice acts prohibit the unlicensed practice of medicine. An automated agent giving diagnostic or treatment advice risks both regulatory exposure and patient harm.

**Design stance:** the agent provides **logistical** help only (scheduling, intake capture, routing). Any clinical question is **escalated to a nurse line or human**, never answered. Symptom descriptions that suggest an emergency trigger immediate emergency routing (§ AGENT_POLICY.md).

---

## 7. Accessibility & language access

- **ADA** effective-communication obligations and **Section 1557 of the ACA** (nondiscrimination, including meaningful access for **limited-English-proficiency** patients) mean a patient-access system should support interpreter/relay access and not create access barriers.
- **Design stance:** support TTY/relay handoff and a clear path to a human; if multilingual support is offered, validate STT/TTS quality per language rather than assuming parity (see §8 on accuracy).

---

## 8. Accuracy as a compliance issue

In healthcare, transcription accuracy is a safety-and-compliance concern, not just UX:

- General-purpose ASR can fail on medical terminology far more often than headline word-error-rate benchmarks suggest — drug-name error rates several times higher than overall WER have been reported in clinical-audio studies. A misheard medication name is a **documentable PHI-handling failure**.
- **Design stance:** select STT on **medical-term accuracy**, measure **drug-name WER separately** in the eval suite (see `eval/`), and keep a human in the loop wherever a misrecognition could cause harm.

---

## 9. Interoperability standards (EHR integration)

- **HL7 FHIR (R4/R5)** is the interoperability standard for reading/writing EHR data; **US Core** profiles and **USCDI** define expected data classes; **SMART on FHIR** handles authorization.
- The **21st Century Cures Act** information-blocking rules shape how data must be made available.
- **Design stance:** integrate via a **synthetic FHIR server** (e.g. a HAPI FHIR instance seeded with Synthea-generated data). Never point the reference repo at a real EHR.

---

## 10. Operational attestations & data handling

- **SOC 2 Type II** is the expected operational security attestation for a vendor in this space; request the actual report, don't take a logo's word for it.
- **Encryption** at rest and in transit; **audit logging** of every PHI access; **MFA** on every system touching ePHI; **role-based access**; **defined retention** with PHI minimization.
- **Transcripts:** redact PHI before storage (see `postcall/redact.py`); store only what a documented retention policy justifies; never write raw PHI into application logs or telemetry.

---

## 11. Compliance checklist (engineering-facing)

- [ ] Every PHI hop (telephony, STT, LLM, TTS, platform, storage) maps to a BAA-covered, in-scope endpoint — diagrammed in `docs/phi-dataflow.svg`.
- [ ] Recording/automated-assistant disclosure on every call; consent posture documented.
- [ ] Identity verified before any PHI is disclosed; false-accept weighted heaviest in eval.
- [ ] Agent never gives clinical advice; clinical questions escalate.
- [ ] Agent never approves a refill; controlled substances always escalate to a human prescriber.
- [ ] Emergency language routed to 911/ER + human immediately.
- [ ] Encryption at rest + in transit; MFA; audit logging; least privilege.
- [ ] PHI redacted before transcript storage; retention policy enforced; no PHI in logs.
- [ ] Drug-name WER measured separately; accuracy thresholds defined.
- [ ] All of the above are enforced in code and covered by the safety eval — not prompt-only.
- [ ] Synthetic data only; no real EHR/telephony connection.

---

*Citations to specific CFR sections and public rules above are to public law and are provided for engineering orientation. Verify currency and applicability with counsel before any real deployment.*
