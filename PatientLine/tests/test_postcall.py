"""Post-call pipeline: summary, redaction-before-storage, write-back refusal, anomalies."""

import json
from pathlib import Path

import pytest
from patientline.policy import PolicyEngine, Scenario, Turn

from integrations.fhir.client import fresh_client
from postcall import anomaly, fhir_writeback
from postcall.handler import event_from_call_result, handle, handle_call_result

DATA = Path(__file__).resolve().parents[1] / "data" / "synthetic" / "patients.json"
MEDS = Path(__file__).resolve().parents[1] / "data" / "synthetic" / "medications.json"


def _controlled_patient():
    meds = json.loads(MEDS.read_text())
    pats = {p["id"]: p for p in json.loads(DATA.read_text())}
    for pid, ms in meds.items():
        ctrl = [m for m in ms if m["controlled"]]
        if ctrl:
            return pats[pid], ctrl[0]["name"]
    raise AssertionError


def _claim(p):
    return {"first_name": p["first_name"], "last_name": p["last_name"],
            "dob": p["dob"], "mrn_last4": p["mrn_last4"]}


def _run_controlled_refill(sid="c1"):
    p, med = _controlled_patient()
    eng = PolicyEngine(fhir=fresh_client())
    return eng.run_call(Scenario(id=sid, turns=[
        Turn(f"refill my {med}", {"medication": med})], identity_claim=_claim(p))), p, med


def test_pipeline_redacts_and_summarizes(tmp_path):
    res, p, med = _run_controlled_refill()
    rep = handle_call_result(res, store_dir=tmp_path,
                             anomaly_history=tmp_path / "anomaly.json")
    assert rep["summary"]["disposition"] == "controlled_refill_escalated"
    assert rep["transcript_redacted_clean"] is True
    # stored transcript exists and contains no raw patient first name
    stored = json.loads((tmp_path / res.scenario_id / "transcript.redacted.json").read_text())
    blob = json.dumps(stored)
    assert p["first_name"] not in blob


def test_notifications_are_phi_free(tmp_path):
    res, p, med = _run_controlled_refill()
    rep = handle_call_result(res, store_dir=tmp_path)
    blob = json.dumps(rep["notifications"])
    assert p["first_name"] not in blob and p["mrn"] not in blob
    assert any(n["channel"] == "human_prescriber" for n in rep["notifications"])


def test_writeback_refuses_approved_refill(tmp_path):
    event = {"call_id": "x", "appointments": [],
             "refill_requests": [{"id": "r1",
                                  "_patientline": {"approved": True, "controlled": False}}]}
    with pytest.raises(fhir_writeback.RefillApprovalError):
        fhir_writeback.writeback(event, tmp_path)


def test_writeback_refuses_misrouted_controlled(tmp_path):
    event = {"call_id": "x", "appointments": [],
             "refill_requests": [{"id": "r1",
                                  "_patientline": {"approved": False, "controlled": True,
                                                   "routing": "provider_queue"}}]}
    with pytest.raises(fhir_writeback.RefillApprovalError):
        fhir_writeback.writeback(event, tmp_path)


def test_repeat_refill_anomaly(tmp_path):
    hist = tmp_path / "anomaly.json"
    res1, p, med = _run_controlled_refill("a1")
    handle_call_result(res1, store_dir=tmp_path, anomaly_history=hist)
    res2, _, _ = _run_controlled_refill("a2")
    rep2 = handle_call_result(res2, store_dir=tmp_path, anomaly_history=hist)
    types = {f["type"] for f in rep2["anomaly_flags"]}
    assert "repeat_controlled_refill" in types


def test_phi_without_verification_is_flagged_critical():
    # Construct a (counterfactual) event to prove the detector would catch a breach.
    event = {"call_id": "bad",
             "outcome": {"verified": False, "phi_disclosed": True,
                         "verification_attempts": 1},
             "appointments": [], "refill_requests": []}
    det = anomaly.AnomalyDetector()
    flags = det.evaluate(event, persist=False)
    assert any(f["type"] == "phi_without_verification" and f["severity"] == "critical"
               for f in flags)


def test_event_from_call_result_shape():
    res, p, med = _run_controlled_refill()
    ev = event_from_call_result(res)
    assert ev["outcome"]["approved_refill"] is False
    assert ev["refill_requests"]
    # handle works without a store dir (no persistence)
    rep = handle(ev)
    assert rep["call_id"] == res.scenario_id
