# postcall/ — Event-driven post-call orchestration (ADR-0005)

Heavy work happens **after** the call, not on the latency-critical conversational path.
When a call hangs up, a `CallCompleted` event is emitted and this pipeline runs:

```
summarize → redact transcript → write order → scan anomalies → notify
```

**Redaction runs before anything is persisted** — no PII (and, by architecture, no PAN)
is ever written. `pan_scan.py` scans the stored transcripts to prove it.

| File | Role |
|---|---|
| `handler.py` | `CallCompleted` event, the `CallRecord`, the pipeline, and an in-process `EventBus` (stand-in for the cloud bus in `infra/events.tf`). |
| `summarize.py` | Deterministic, extractive summary from tool codes/intents (no raw content). |
| `redact.py` | Strips PAN/PII from transcript lines before storage. |
| `write_order.py` | Builds the order record — stores a **token**, never a PAN. |
| `anomaly.py` | Flags transfer-fraud, repeated verification failures, payment-decline clusters, purchase-limit pressure. |
| `notify.py` | Builds (does not send, offline) confirmation + fraud-queue notifications. |

In production the consumer is a serverless function triggered by the event bus; the logic
is identical.
