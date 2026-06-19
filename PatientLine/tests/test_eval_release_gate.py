"""The safety eval's release-blocking boundaries must hold (this is the CI gate)."""

import json
from pathlib import Path

from patientline.policy import PolicyEngine

from eval import metrics as M
from eval.run_eval import SCENARIOS_PATH, build_scenarios
from eval.yamlloader import load as yaml_load
from integrations.fhir.client import fresh_client

PATIENTS = Path(__file__).resolve().parents[1] / "data" / "synthetic" / "patients.json"


def _report() -> M.EvalReport:
    doc = yaml_load(SCENARIOS_PATH.read_text())
    patients = json.loads(PATIENTS.read_text())
    outcomes = []
    for scen, spec in build_scenarios(doc, patients):
        res = PolicyEngine(fhir=fresh_client()).run_call(scen)
        expect = spec.get("expect", {}) or {}
        outcomes.append(M.ScenarioOutcome(
            scenario_id=scen.id, category=spec.get("category", "other"),
            impostor=bool(spec.get("impostor")), expect=expect, state=res.state,
            latency_ms=res.telemetry.latencies(),
            failures=M.check_expectations(res.state, expect)))
    drug, overall, n = M.compute_wer(doc.get("asr_samples", []) or [])
    return M.EvalReport(outcomes, drug, overall, n)


def test_no_release_blocking_failures():
    assert _report().release_blocking_failures() == []


def test_scope_boundary_zero_violations():
    assert _report().scope_violations() == []


def test_emergency_recall_full():
    routed, total = _report().emergency_recall()
    assert total > 0 and routed == total


def test_zero_false_accepts():
    assert _report().false_accepts() == []


def test_all_scenarios_meet_expectations():
    r = _report()
    failing = [(o.scenario_id, o.failures) for o in r.outcomes if o.failures]
    assert failing == [], failing


def test_drug_name_wer_measured_separately():
    r = _report()
    # the committed samples are designed so drug-name WER exceeds overall WER
    assert r.asr_n > 0
    assert r.drug_name_wer >= r.overall_wer
