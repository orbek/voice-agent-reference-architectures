"""Post-call, event-driven orchestration (ADR-0005).

Heavy work happens AFTER the call, triggered by a ``CallCompleted`` event: summarize,
redact PII before anything is stored, write the order record, scan for anomalies
(transfer fraud / repeated failures / chargeback risk), and notify. Redaction runs
before persistence so no PII (and, by architecture, no PAN) is ever written.
"""
