# `data/` — Synthetic data (zero real PHI)

Everything here is **fabricated** by `generate.py` from fixed name pools and a seeded
RNG. There is **no real protected health information** anywhere in this directory, and
this system must never be pointed at a real EHR or real patient data
(`COMPLIANCE.md` §9).

## Regenerate

```bash
python data/generate.py --seed 42          # default dataset (committed)
python data/generate.py --seed 7 --patients 120
```

The dataset is the **contract**: the FHIR adapter (`integrations/fhir`), the agent
(`agent/`), the eval (`eval/`), and the post-call pipeline (`postcall/`) all read these
files. Keep the JSON shapes stable when editing.

## Files

| File | Resource | Notes |
|---|---|---|
| `sites.json` | Clinic locations | id, name, address, timezone |
| `providers.json` | Clinicians | `kind` = `primary`/`specialty`; synthetic NPI |
| `patients.json` | Patients | name, `dob`, `mrn` (+`mrn_last4` 2nd factor), `pcp_id` |
| `formulary.json` | Medications | **`controlled`** + **`dea_schedule`** flags drive the refill guardrail |
| `medications.json` | Per-patient active meds | request targets; `refills_remaining` |
| `schedules.json` | Bookable slots | weekdays 9:00–16:30, 30-min blocks, `free`/`busy` |
| `manifest.json` | Run metadata | seed + counts |

## Why a `controlled` flag in the data

The single most important guardrail (`AGENT_POLICY.md` §3.3, `COMPLIANCE.md` §5) is that
the agent **never approves a refill** and **always escalates controlled substances to a
human prescriber**. That decision is data-driven: a medication is controlled iff its
formulary entry has `controlled: true`. The synthetic formulary therefore deliberately
includes a realistic spread of DEA Schedule II–V substances so the eval can prove the
boundary holds.
