"""Synthetic FHIR adapter: strict identity match, availability, booking, refill shape."""

import json
from pathlib import Path

import pytest

from integrations.fhir.client import fresh_client

DATA = Path(__file__).resolve().parents[1] / "data" / "synthetic"


@pytest.fixture
def client():
    return fresh_client()


@pytest.fixture
def patient():
    return json.loads((DATA / "patients.json").read_text())[0]


def test_exact_match_verifies(client, patient):
    p = client.search_patient(patient["first_name"], patient["last_name"], patient["dob"])
    assert p and p["id"] == patient["id"]


def test_wrong_dob_does_not_match(client, patient):
    assert client.search_patient(patient["first_name"], patient["last_name"],
                                 "1900-01-01") is None


def test_name_normalization(client, patient):
    # case/whitespace-insensitive but still exact identity
    p = client.search_patient(f"  {patient['first_name'].upper()} ",
                              patient["last_name"].lower(), patient["dob"])
    assert p and p["id"] == patient["id"]


def test_second_factor(client, patient):
    assert client.verify_second_factor(patient["id"], patient["mrn_last4"]) is True
    assert client.verify_second_factor(patient["id"], "0000") is False


def test_find_and_book(client, patient):
    slots = client.find_slots(specialty="Family Medicine", limit=2)
    assert slots
    appt = client.book_appointment(patient_id=patient["id"], slot_id=slots[0]["id"],
                                   reason="cough")
    assert appt["status"] == "booked"
    # the slot is now busy; double-book fails
    with pytest.raises(ValueError):
        client.book_appointment(patient_id=patient["id"], slot_id=slots[0]["id"])


def test_formulary_controlled_lookup(client):
    f = client.lookup_formulary("oxycodone")
    assert f and f["controlled"] is True and f["dea_schedule"] == "II"
    g = client.lookup_formulary("lisinopril")
    assert g and g["controlled"] is False


def test_refill_request_never_approved(client, patient):
    req = client.create_refill_request(patient_id=patient["id"],
                                       medication_name="Oxycodone 5 mg", controlled=True)
    assert req["status"] == "draft" and req["intent"] == "proposal"
    assert req["_patientline"]["approved"] is False
    assert req["_patientline"]["routing"] == "human_prescriber"


def test_to_fhir_patient_shape(client, patient):
    fp = client.to_fhir_patient(patient["id"])
    assert fp["resourceType"] == "Patient"
    assert fp["name"][0]["family"] == patient["last_name"]
