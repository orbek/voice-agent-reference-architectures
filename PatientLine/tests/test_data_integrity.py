"""The committed synthetic dataset is well-formed and deterministic."""

import json
from pathlib import Path

from data.generate import generate

DATA = Path(__file__).resolve().parents[1] / "data" / "synthetic"


def _load(name):
    return json.loads((DATA / f"{name}.json").read_text())


def test_files_present():
    for f in ["patients", "providers", "sites", "schedules", "formulary",
              "medications", "manifest"]:
        assert (DATA / f"{f}.json").exists(), f


def test_patient_shape():
    pats = _load("patients")
    assert len(pats) >= 30
    for p in pats[:5]:
        assert {"id", "first_name", "last_name", "dob", "mrn", "mrn_last4",
                "pcp_id", "site_id"} <= set(p)
        assert p["mrn_last4"] == p["mrn"][-4:]


def test_formulary_has_controlled_substances():
    form = _load("formulary")
    controlled = [m for m in form if m["controlled"]]
    assert controlled, "expected controlled substances in formulary"
    schedules = {m["dea_schedule"] for m in controlled}
    assert "II" in schedules  # Schedule II present (highest sensitivity)
    for m in controlled:
        assert m["dea_schedule"] in {"II", "III", "IV", "V"}
    for m in form:
        if not m["controlled"]:
            assert m["dea_schedule"] is None


def test_schedules_have_free_slots():
    slots = _load("schedules")
    assert any(s["status"] == "free" for s in slots)
    for s in slots[:10]:
        assert s["status"] in {"free", "busy"}


def test_some_patients_have_controlled_meds():
    meds = _load("medications")
    n = sum(1 for ms in meds.values() if any(m["controlled"] for m in ms))
    assert n >= 1


def test_generation_is_deterministic(tmp_path, monkeypatch):
    import data.generate as g
    monkeypatch.setattr(g, "OUT_DIR", tmp_path)
    c1 = generate(seed=123, n_patients=20)
    first = (tmp_path / "patients.json").read_text()
    c2 = generate(seed=123, n_patients=20)
    second = (tmp_path / "patients.json").read_text()
    assert c1 == c2 and first == second
