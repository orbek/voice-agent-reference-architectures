# `integrations/fhir/` — Synthetic FHIR adapter

An **in-process** stand-in for a real FHIR server (HAPI FHIR seeded with Synthea data),
per `COMPLIANCE.md` §9. It loads `data/synthetic/*.json` and exposes FHIR R4-shaped
operations behind a small interface, so a real SMART-on-FHIR client could be dropped in
without changing the agent or post-call code.

> **Never** point this at a real EHR. Synthetic data only.

## Why in-process (assumption A6)

The repo must run with **zero external services**. A real HAPI FHIR container would add
an operational dependency for no additional learning value at the reference stage. The
adapter is structured so the seam is obvious: swap `SyntheticFHIRClient` for a real
client implementing the same methods.

## Operations

| Method | FHIR analog | Used by |
|---|---|---|
| `search_patient(first, last, dob)` | `GET /Patient?...` | identity verification |
| `verify_second_factor(pid, mrn_last4)` | identifier match | step-up verification |
| `get_medications(pid)` | `MedicationRequest?subject=` | refill flow |
| `lookup_formulary(name)` | terminology lookup | controlled-substance check |
| `find_slots(...)` | `Slot?status=free` | availability |
| `book_appointment(...)` | `POST /Appointment` | scheduling write-back |
| `create_refill_request(...)` | `POST /MedicationRequest` | refill request write-back |

## The refill-request invariant

`create_refill_request` writes a `MedicationRequest` with **`status: "draft"`,
`intent: "proposal"`** and `_patientline.approved: false`. That combination means *a
request awaiting a prescriber* — never an active, dispensable order. Controlled
substances get `routing: "human_prescriber"`. The agent has no code path that produces
an approved order; approval is a licensed prescriber's act (`COMPLIANCE.md` §5).

## Identity matching is strict, not fuzzy

`search_patient` normalizes names (lowercase, strip accents/punctuation/whitespace) and
requires an **exact** match on first, last, and date of birth. A query that matches more
than one patient returns `None` (ambiguous → do not auto-verify). Strictness is
deliberate: a false-accept discloses PHI to the wrong person and is weighted far above a
false-reject (`AGENT_POLICY.md` §4, ADR-0006).
