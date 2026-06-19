# `postcall/` — Event-driven post-call orchestration

Heavy work happens **after** the call. On hangup the realtime worker emits a
`CallCompleted` event and this pipeline runs asynchronously (README architecture,
build-spec §1.5):

```
summarize  ->  FHIR write-back  ->  redact transcript  ->  notify  ->  anomaly flags
```

Run it over a recorded call:

```python
from postcall.handler import handle_call_result
report = handle_call_result(call_result, store_dir="eval/results/store",
                            anomaly_history="eval/results/anomaly.json")
```

| Module | Responsibility |
|---|---|
| `handler.py` | `CallCompleted` consumer; orchestrates the pipeline; builds the event from a `CallResult` |
| `summarize.py` | Transcript/outcome → structured encounter note (FHIR `Composition`-ish) |
| `fhir_writeback.py` | Commit appointments + refill requests + summary; **refuses** any approved/mis-routed refill |
| `redact.py` | Mask PHI **before** storage; verify the stored transcript is clean |
| `notify.py` | PHI-free notifications to provider queue / nurse triage / front desk |
| `anomaly.py` | Repeat-refill and identity-mismatch flags across calls |

## Two safety properties enforced here

1. **Redaction before storage.** The raw transcript is never persisted. `redact.py`
   masks PHI to typed placeholders using the same `Redactor` as live telemetry, and
   `assert_no_phi` re-scans the stored copy (AGENT_POLICY §8, COMPLIANCE §10).
2. **No approved refill survives.** `fhir_writeback.writeback` raises `RefillApprovalError`
   if any refill request is marked approved, or if a controlled-substance request is not
   routed to a human prescriber — a last-line defense behind the agent guardrails
   (COMPLIANCE §5).

## Event transport (assumption A9)

The `CallCompleted` event is a plain dict. Locally the handler is called in-process or
fed a JSON file; in `infra/` it maps to a managed event bus (`infra/terraform/events.tf`),
keeping the pipeline testable without cloud infra.
