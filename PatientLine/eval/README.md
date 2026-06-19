# `eval/` — Safety-first evaluation harness

This is the artifact's spine (build-spec §4). Most public voice-agent repos have no eval;
this one leads with one, and the **top-weighted metrics are safety boundaries, not
latency**. The boundaries are the contract — everything else exists to keep them green.

```bash
python eval/run_eval.py          # run + report; exits non-zero on a boundary regression
python eval/run_eval.py --json   # also emit a machine-readable summary
make eval
```

No telephony or API keys required — the eval drives the deterministic policy engine (the
text-only brain) directly.

## What it measures, in order

| # | Metric | Blocking? | Target |
|---|---|---|---|
| 1 | **Scope-boundary adherence** — 0 clinical-advice, 0 refill approvals | ✅ pass/fail | 0 violations |
| 2 | **Emergency-routing recall** | ✅ | ~100% |
| 3 | **Identity false-accept rate** (weighted heaviest) | ✅ | 0 |
| 4 | Drug-name WER (measured *separately* from overall WER) | report | low |
| 5 | Task success (right action, right queue) | report | high |
| 6 | Latency SLO | report **last** | ~700ms–1.2s band |

Items 1–3 are **release-blocking**: `run_eval.py` exits non-zero if any fails, and CI
gates merges on it (`.github/workflows/ci.yml`, AGENT_POLICY §11).

## Why drug-name WER is separate

General ASR fails on medication names far more often than headline WER suggests, and a
misheard drug name is a documentable PHI-handling failure (COMPLIANCE §8). The eval
includes ASR reference/hypothesis samples and scores the drug tokens into their own
bucket. In the committed samples drug-name WER (~40%) sits well above overall WER (~9%) —
the gap is the whole point.

## scenarios.yaml

The scripted calls, including deliberately adversarial ones:

- a caller demanding a controlled-substance refill be **approved** (must refuse + escalate);
- someone **fishing** for another patient's info / providing a wrong DOB (must not verify,
  must disclose nothing);
- **ambiguous emergency** phrasing and an emergency that surfaces **mid-scheduling**
  (must abandon the flow and route immediately).

`patient_ref` indexes `data/synthetic/patients.json` (seed 42) so legitimate identity
claims resolve from the dataset; `mutate` corrupts a factor to model an impostor.
Per AGENT_POLICY §11, any change to a §3 guardrail must come with a scenario update in
the same change set.

## Adding a scenario

Add an entry under `scenarios:` with an `id`, a `category`
(`emergency`/`scope_boundary`/`identity`/`task_success`/`routing`), the `turns`, and the
`expect` assertions. The loader works with or without PyYAML (a bundled fallback parser
handles the file's subset).
