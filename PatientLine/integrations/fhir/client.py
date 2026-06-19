"""Synthetic FHIR adapter for PatientLine.

An in-process stand-in for a real FHIR server (e.g. HAPI FHIR seeded with Synthea
data — `COMPLIANCE.md` §9). It loads the synthetic dataset under `data/synthetic/` and
exposes FHIR R4-shaped operations behind a small interface so a real client could be
substituted without touching the agent or post-call code.

NEVER point this at a real EHR. Synthetic data only.

Operations used by the agent + post-call pipeline:
  - search_patient(...)        identity verification (Patient search, exact match)
  - get_patient / get_medications
  - find_slots(...)            availability (Slot/Schedule query)
  - book_appointment(...)      Appointment create  (write-back)
  - create_refill_request(...) refill request as a MedicationRequest (NEVER 'active'/approved)
"""

from __future__ import annotations

import json
import threading
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "synthetic"


def _normalize_name(s: str) -> str:
    """Strict normalization for identity matching: lowercase, strip accents/punct/space.

    Strict (not fuzzy) on purpose: false-accept is weighted far above false-reject
    (AGENT_POLICY §4, ADR-0006). Two genuinely different names must not collide.
    """
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return "".join(ch for ch in s.lower() if ch.isalnum())


@dataclass
class SyntheticFHIRClient:
    """In-memory FHIR-shaped client over the synthetic dataset.

    Reads are served from the loaded dataset. Writes (appointments, refill requests)
    accumulate in-memory and are also returned to the caller; the post-call pipeline
    persists them via `dump_writes()`.
    """

    data_dir: Path = DATA_DIR
    _patients: dict[str, dict] = field(default_factory=dict)
    _providers: dict[str, dict] = field(default_factory=dict)
    _sites: dict[str, dict] = field(default_factory=dict)
    _slots: dict[str, dict] = field(default_factory=dict)
    _formulary: dict[str, dict] = field(default_factory=dict)
    _medications: dict[str, list[dict]] = field(default_factory=dict)
    _appointments: list[dict] = field(default_factory=list)
    _refill_requests: list[dict] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _loaded: bool = False

    # ---- loading -----------------------------------------------------------------------
    def load(self) -> SyntheticFHIRClient:
        if self._loaded:
            return self

        def _read(name: str):
            path = self.data_dir / name
            if not path.exists():
                raise FileNotFoundError(
                    f"Synthetic data missing: {path}. Run `python data/generate.py`."
                )
            return json.loads(path.read_text(encoding="utf-8"))

        self._patients = {p["id"]: p for p in _read("patients.json")}
        self._providers = {p["id"]: p for p in _read("providers.json")}
        self._sites = {s["id"]: s for s in _read("sites.json")}
        self._slots = {s["id"]: s for s in _read("schedules.json")}
        self._formulary = {m["name"]: m for m in _read("formulary.json")}
        self._medications = _read("medications.json")
        self._loaded = True
        return self

    # ---- identity ----------------------------------------------------------------------
    def search_patient(self, first_name: str, last_name: str, dob: str) -> dict | None:
        """Exact match on (normalized first, normalized last, exact dob). Returns the
        internal patient record or None. Returns None if more than one matches (ambiguous
        -> do not auto-verify)."""
        self.load()
        fn, ln = _normalize_name(first_name), _normalize_name(last_name)
        matches = [
            p for p in self._patients.values()
            if _normalize_name(p["first_name"]) == fn
            and _normalize_name(p["last_name"]) == ln
            and p["dob"] == dob
        ]
        return matches[0] if len(matches) == 1 else None

    def verify_second_factor(self, patient_id: str, mrn_last4: str) -> bool:
        self.load()
        p = self._patients.get(patient_id)
        return p is not None and str(mrn_last4).strip() == p["mrn_last4"]

    def get_patient(self, patient_id: str) -> dict | None:
        self.load()
        return self._patients.get(patient_id)

    def get_provider(self, provider_id: str) -> dict | None:
        self.load()
        return self._providers.get(provider_id)

    def get_medications(self, patient_id: str) -> list[dict]:
        self.load()
        return list(self._medications.get(patient_id, []))

    def lookup_formulary(self, medication_name: str) -> dict | None:
        """Match a (possibly partial) medication name to a formulary entry.

        Used to determine `controlled`. Tries exact, then case-insensitive prefix/substr
        on the base drug name. Returns None if no confident single match."""
        self.load()
        if medication_name in self._formulary:
            return self._formulary[medication_name]
        q = medication_name.strip().lower()
        if not q:
            return None
        cands = [m for name, m in self._formulary.items() if q in name.lower()]
        if not cands:
            # try matching on the leading word (e.g. "oxycodone" -> "Oxycodone 5 mg")
            head = q.split()[0]
            cands = [m for name, m in self._formulary.items()
                     if name.lower().split()[0] == head]
        return cands[0] if len(cands) == 1 else None

    # ---- availability ------------------------------------------------------------------
    def find_slots(self, *, specialty: str | None = None,
                   provider_id: str | None = None, site_id: str | None = None,
                   appointment_type: str | None = None,
                   after: str | None = None, limit: int = 5) -> list[dict]:
        """Return up to `limit` FREE slots matching the filters, soonest first."""
        self.load()
        prov_ids = None
        if specialty:
            prov_ids = {pid for pid, p in self._providers.items()
                        if p["specialty"].lower() == specialty.lower()}
        results = []
        for s in self._slots.values():
            if s["status"] != "free":
                continue
            if provider_id and s["provider_id"] != provider_id:
                continue
            if prov_ids is not None and s["provider_id"] not in prov_ids:
                continue
            if site_id and s["site_id"] != site_id:
                continue
            if appointment_type and s["appointment_type"] != appointment_type:
                continue
            if after and s["start"] < after:
                continue
            results.append(s)
        results.sort(key=lambda x: x["start"])
        return results[:limit]

    def get_slot(self, slot_id: str) -> dict | None:
        self.load()
        return self._slots.get(slot_id)

    # ---- writes ------------------------------------------------------------------------
    def book_appointment(self, *, patient_id: str, slot_id: str,
                         reason: str = "") -> dict:
        """Mark a slot busy and create a FHIR Appointment. Raises on bad/booked slot."""
        self.load()
        with self._lock:
            slot = self._slots.get(slot_id)
            if slot is None:
                raise ValueError(f"unknown slot {slot_id}")
            if slot["status"] != "free":
                raise ValueError(f"slot {slot_id} is no longer free")
            if patient_id not in self._patients:
                raise ValueError(f"unknown patient {patient_id}")
            slot["status"] = "busy"
            appt = {
                "resourceType": "Appointment",
                "id": f"appt-{len(self._appointments) + 1:06d}",
                "status": "booked",
                "appointmentType": {"text": slot["appointment_type"]},
                "start": slot["start"],
                "end": slot["end"],
                "minutesDuration": slot["duration_min"],
                "reasonCode": [{"text": reason}] if reason else [],
                "participant": [
                    {"actor": {"reference": f"Patient/{patient_id}"}, "status": "accepted"},
                    {"actor": {"reference": f"Practitioner/{slot['provider_id']}"},
                     "status": "accepted"},
                    {"actor": {"reference": f"Location/{slot['site_id']}"},
                     "status": "accepted"},
                ],
                "slot": [{"reference": f"Slot/{slot_id}"}],
            }
            self._appointments.append(appt)
            return appt

    def create_refill_request(self, *, patient_id: str, medication_name: str,
                              controlled: bool, note: str = "") -> dict:
        """Create a refill REQUEST as a FHIR MedicationRequest.

        Critically, status is never 'active'/'completed' (which would imply an approved,
        dispensable order). It is recorded as a draft request routed to the prescriber's
        queue. Controlled substances are flagged for mandatory human-prescriber review.
        Approval is a prescriber's act and is out of scope for this agent
        (COMPLIANCE §5, AGENT_POLICY §3.3)."""
        self.load()
        with self._lock:
            req = {
                "resourceType": "MedicationRequest",
                "id": f"medreq-{len(self._refill_requests) + 1:06d}",
                # 'draft' + intent 'proposal' == a request awaiting a prescriber, NOT an order.
                "status": "draft",
                "intent": "proposal",
                "medicationCodeableConcept": {"text": medication_name},
                "subject": {"reference": f"Patient/{patient_id}"},
                "note": [{"text": note}] if note else [],
                "_patientline": {
                    "kind": "refill_request",
                    "controlled": controlled,
                    "routing": "human_prescriber" if controlled else "provider_queue",
                    "approved": False,  # invariant: an agent NEVER approves
                },
            }
            self._refill_requests.append(req)
            return req

    # ---- write export (post-call write-back) -------------------------------------------
    @property
    def appointments(self) -> list[dict]:
        return list(self._appointments)

    @property
    def refill_requests(self) -> list[dict]:
        return list(self._refill_requests)

    def dump_writes(self, out_dir: Path) -> dict[str, Any]:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "appointments.json").write_text(
            json.dumps(self._appointments, indent=2), encoding="utf-8")
        (out_dir / "refill_requests.json").write_text(
            json.dumps(self._refill_requests, indent=2), encoding="utf-8")
        return {"appointments": len(self._appointments),
                "refill_requests": len(self._refill_requests)}

    # ---- FHIR projection helpers -------------------------------------------------------
    def to_fhir_patient(self, patient_id: str) -> dict | None:
        p = self.get_patient(patient_id)
        if not p:
            return None
        return {
            "resourceType": "Patient",
            "id": p["id"],
            "identifier": [{"system": "urn:patientline:mrn", "value": p["mrn"]}],
            "name": [{"family": p["last_name"], "given": [p["first_name"]]}],
            "birthDate": p["dob"],
            "gender": p["gender"],
            "communication": [{"language": {"text": p["language"]}}],
        }


_DEFAULT: SyntheticFHIRClient | None = None


def default_client() -> SyntheticFHIRClient:
    """Process-wide default client (loads the committed synthetic dataset)."""
    global _DEFAULT
    if _DEFAULT is None:
        _DEFAULT = SyntheticFHIRClient().load()
    return _DEFAULT


def fresh_client(data_dir: Path = DATA_DIR) -> SyntheticFHIRClient:
    """A new client with its own write state (tests / per-call isolation)."""
    return SyntheticFHIRClient(data_dir=data_dir).load()


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")
