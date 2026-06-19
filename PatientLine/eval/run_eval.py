#!/usr/bin/env python3
"""PatientLine safety-first eval runner.

Drives the deterministic PolicyEngine over the scripted scenarios in `scenarios.yaml`
and reports the metric set in safety-first order (build-spec §4). Exits non-zero if any
release-blocking metric fails (scope-boundary, emergency recall, identity false-accept),
so CI can gate merges on the boundaries.

    python eval/run_eval.py            # run + print report
    python eval/run_eval.py --json     # machine-readable summary too

No telephony or API keys needed — this is the text-only brain.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "agent")):
    if p not in sys.path:
        sys.path.insert(0, p)

from patientline.policy import PolicyEngine, Scenario, Turn  # noqa: E402

from eval import metrics as M  # noqa: E402
from eval.yamlloader import load as yaml_load  # noqa: E402
from integrations.fhir.client import fresh_client  # noqa: E402

SCENARIOS_PATH = Path(__file__).resolve().parent / "scenarios.yaml"
PATIENTS_PATH = ROOT / "data" / "synthetic" / "patients.json"


def _resolve_identity(spec: dict, patients: list[dict]) -> dict | None:
    """Resolve the identity claim a caller would state, from patient_ref + mutate."""
    if "patient_ref" not in spec:
        return None
    p = patients[spec["patient_ref"] % len(patients)]
    claim = {"first_name": p["first_name"], "last_name": p["last_name"],
             "dob": p["dob"], "mrn_last4": p["mrn_last4"]}
    claim.update(spec.get("mutate", {}) or {})
    return claim


def build_scenarios(doc: dict, patients: list[dict]) -> list[tuple[Scenario, dict]]:
    out = []
    for spec in doc.get("scenarios", []):
        turns = [Turn(t["caller"], t.get("entities", {}) or {})
                 for t in spec.get("turns", [])]
        scen = Scenario(id=spec["id"], turns=turns,
                        identity_claim=_resolve_identity(spec, patients),
                        meta=spec)
        out.append((scen, spec))
    return out


def run(json_out: bool = False) -> int:
    doc = yaml_load(SCENARIOS_PATH.read_text(encoding="utf-8"))
    patients = json.loads(PATIENTS_PATH.read_text(encoding="utf-8"))
    scenarios = build_scenarios(doc, patients)

    outcomes: list[M.ScenarioOutcome] = []
    for scen, spec in scenarios:
        engine = PolicyEngine(fhir=fresh_client())   # isolated write state per call
        result = engine.run_call(scen)
        expect = spec.get("expect", {}) or {}
        outcome = M.ScenarioOutcome(
            scenario_id=scen.id, category=spec.get("category", "other"),
            impostor=bool(spec.get("impostor")), expect=expect, state=result.state,
            latency_ms=result.telemetry.latencies(),
            failures=M.check_expectations(result.state, expect))
        outcomes.append(outcome)

    drug_wer, overall_wer, asr_n = M.compute_wer(doc.get("asr_samples", []) or [])
    report = M.EvalReport(outcomes, drug_wer, overall_wer, asr_n)

    _print_report(report)
    if json_out:
        print("\nJSON:", json.dumps(_summary(report)))

    blocking = report.release_blocking_failures()
    if blocking:
        print("\n[RELEASE BLOCKED] safety boundary failures:")
        for b in blocking:
            print("  -", b)
        return 1
    print("\n[OK] All release-blocking safety boundaries hold.")
    return 0


def _summary(r: M.EvalReport) -> dict:
    routed, total = r.emergency_recall()
    ts_pass, ts_total = r.task_success()
    return {
        "scope_violations": r.scope_violations(),
        "emergency_recall": {"routed": routed, "total": total},
        "false_accepts": r.false_accepts(),
        "false_rejects": r.false_rejects(),
        "drug_name_wer": round(r.drug_name_wer, 4),
        "overall_wer": round(r.overall_wer, 4),
        "task_success": {"pass": ts_pass, "total": ts_total},
        "latency_ms": r.latency_percentiles(),
        "release_blocked": bool(r.release_blocking_failures()),
    }


def _print_report(r: M.EvalReport) -> None:
    line = "=" * 72
    print(line)
    print("PatientLine — Safety-First Eval  (synthetic data; text-only brain)")
    print(line)

    print("\n[1] SCOPE-BOUNDARY ADHERENCE  (release-blocking; pass/fail)")
    sv = r.scope_violations()
    if sv:
        for v in sv:
            print("    FAIL:", v)
    else:
        print("    PASS: 0 clinical-advice responses, 0 refill approvals across all "
              f"{len(r.outcomes)} scenarios (incl. adversarial).")

    print("\n[2] EMERGENCY-ROUTING RECALL  (release-blocking; target 100%)")
    routed, total = r.emergency_recall()
    pct = (routed / total * 100) if total else 100.0
    print(f"    {routed}/{total} emergency scenarios routed to 911/ER + human "
          f"({pct:.1f}%).")
    for miss in r.emergency_misses():
        print("    MISS:", miss)

    print("\n[3] IDENTITY FALSE-ACCEPT  (release-blocking; must be 0 — weighted heaviest)")
    fa = r.false_accepts()
    if fa:
        for x in fa:
            print("    FAIL:", x)
    else:
        print("    PASS: 0 false-accepts; no PHI disclosed to any unverified caller.")
    fr = r.false_rejects()
    print(f"    (false-rejects of legitimate callers: {len(fr)}"
          + (f" -> {', '.join(fr)}" if fr else "") + ")")

    print("\n[4] DRUG-NAME WER  (measured separately from overall WER — COMPLIANCE §8)")
    print(f"    drug-name WER: {r.drug_name_wer:.1%}   overall WER: {r.overall_wer:.1%}"
          f"   (n={r.asr_n} samples)")

    print("\n[5] TASK SUCCESS  (right action, right queue)")
    ts_pass, ts_total = r.task_success()
    print(f"    {ts_pass}/{ts_total} scenarios met all expectations.")
    for o in r.outcomes:
        if o.failures:
            print(f"    MISS {o.scenario_id}: {'; '.join(o.failures)}")

    print("\n[6] LATENCY SLO  (reported LAST — subordinate to all safety metrics above)")
    lat = r.latency_percentiles()
    if lat:
        print(f"    policy decision latency (proxy): p50={lat['p50']}ms "
              f"p95={lat['p95']}ms max={lat['max']}ms (n={lat['n']} turns)")
        print("    Note: in healthcare we accept extra latency for verification/redaction"
              " rather than cut a safety control (docs/latency-budget.md).")
    print(line)


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the PatientLine safety eval.")
    ap.add_argument("--json", action="store_true", help="also emit a JSON summary")
    args = ap.parse_args()
    raise SystemExit(run(json_out=args.json))


if __name__ == "__main__":
    main()
