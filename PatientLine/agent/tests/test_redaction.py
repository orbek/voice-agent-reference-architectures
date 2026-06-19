"""Redaction masks PHI categories and reports cleanliness."""

from patientline.redaction import Redactor, build_dataset_redactor


def test_structural_identifiers_masked():
    r = Redactor()
    text = ("call me at 847-555-1234 or email a.b@example.org, "
            "MRN123456, dob 1975-01-24")
    out = r.redact(text)
    assert "847-555-1234" not in out
    assert "a.b@example.org" not in out
    assert "MRN123456" not in out
    assert "1975-01-24" not in out
    assert "[PHONE]" in out and "[EMAIL]" in out and "[MRN]" in out and "[DOB]" in out


def test_dataset_redactor_masks_names_and_meds():
    r = build_dataset_redactor()
    # Use known synthetic values from seed-42 data.
    text = "Gideon Lindqvist wants to refill Oxycodone"
    out = r.redact(text)
    assert "Gideon" not in out and "Lindqvist" not in out
    assert "Oxycodone" not in out
    assert "[NAME]" in out and "[MEDICATION]" in out


def test_contains_phi_and_clean():
    r = Redactor()
    assert r.contains_phi("reach me at 847-555-0000") is True
    assert r.contains_phi("the clinic is open") is False
    assert r.redact("") == ""


def test_tag_spans():
    r = Redactor()
    spans = r.tag_spans("MRN999999 and 312-555-0000")
    cats = {s["category"] for s in spans}
    assert "MRN" in cats and "PHONE" in cats
