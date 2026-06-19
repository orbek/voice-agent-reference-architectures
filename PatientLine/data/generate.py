#!/usr/bin/env python3
"""Synthetic data generator for PatientLine (Lakeshore Medical Group).

Generates a deterministic, Synthea-flavored synthetic dataset:

  - sites.json       Clinic locations.
  - providers.json   Clinicians across primary care + a few specialties.
  - patients.json    Patients with name, DOB, MRN, contact, PCP, language.
  - formulary.json   Medications with controlled-substance + DEA-schedule flags.
  - medications.json Per-patient active medication lists (request targets).
  - schedules.json   Bookable appointment slots for ~2 weeks.

ZERO REAL PHI. Every value is fabricated from fixed name pools and a seeded RNG.
Run: `python data/generate.py --seed 42`

The dataset is the *contract*: the FHIR adapter, the agent, the eval, and the
post-call pipeline all read these files. Keep the shapes stable.
"""

from __future__ import annotations

import argparse
import json
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent / "synthetic"

PRACTICE_NAME = "Lakeshore Medical Group"

# --- Fixed, obviously-synthetic name pools (no resemblance to real people) -------------
FIRST_NAMES = [
    "Avery", "Bria", "Cyrus", "Dalia", "Emory", "Faye", "Gideon", "Hana", "Idris",
    "Juno", "Kasper", "Lina", "Mateo", "Noor", "Otto", "Priya", "Quincy", "Rafa",
    "Soraya", "Tobin", "Uma", "Vesper", "Wren", "Xan", "Yara", "Zane", "Caleb",
    "Delphine", "Esme", "Flynn", "Greta", "Hugo", "Imani", "Jonah", "Kira", "Leon",
]
LAST_NAMES = [
    "Aldridge", "Brennan", "Castellano", "Davenport", "Eckhart", "Fontaine",
    "Grimaldi", "Holloway", "Ibarra", "Jovanovic", "Kowalski", "Lindqvist",
    "Marchetti", "Nakamura", "Okafor", "Pemberton", "Quintero", "Rosenthal",
    "Sigurdsson", "Thornbury", "Underwood", "Vasquez", "Whitlock", "Xiong",
    "Yamamoto", "Zelaya", "Abernathy", "Bardes", "Caldwell", "Dietrich",
]
LANGUAGES = ["en", "en", "en", "en", "es", "es", "zh", "vi", "ht"]  # weighted toward en
STREETS = [
    "Lakeshore Dr", "Birchwood Ave", "Harbor Point Rd", "Maple Hollow Ln",
    "Cedar Mill Way", "Sunset Ridge Blvd", "Old Mill Rd", "Linden St",
]
CITIES = [("Evanston", "IL", "60201"), ("Glenview", "IL", "60025"), ("Skokie", "IL", "60076")]

SPECIALTIES = [
    ("Family Medicine", "primary"),
    ("Internal Medicine", "primary"),
    ("Pediatrics", "primary"),
    ("Cardiology", "specialty"),
    ("Dermatology", "specialty"),
    ("Endocrinology", "specialty"),
]

APPT_TYPES = [
    ("routine", "Routine visit", 30),
    ("follow-up", "Follow-up", 20),
    ("new-patient", "New patient", 45),
    ("physical", "Annual physical", 45),
]

# Medications. controlled=True ones MUST always escalate (DEA schedules II-V).
# Schedule II controlled substances are the highest-sensitivity.
FORMULARY = [
    # name, rxnorm (synthetic), controlled, schedule, refillable, common_use
    ("Lisinopril 10 mg", "RX-0001", False, None, True, "blood pressure"),
    ("Atorvastatin 20 mg", "RX-0002", False, None, True, "cholesterol"),
    ("Metformin 500 mg", "RX-0003", False, None, True, "type 2 diabetes"),
    ("Levothyroxine 50 mcg", "RX-0004", False, None, True, "thyroid"),
    ("Amlodipine 5 mg", "RX-0005", False, None, True, "blood pressure"),
    ("Omeprazole 20 mg", "RX-0006", False, None, True, "acid reflux"),
    ("Albuterol HFA inhaler", "RX-0007", False, None, True, "asthma"),
    ("Sertraline 50 mg", "RX-0008", False, None, True, "depression"),
    ("Losartan 50 mg", "RX-0009", False, None, True, "blood pressure"),
    ("Montelukast 10 mg", "RX-0010", False, None, True, "allergies/asthma"),
    ("Amoxicillin 500 mg", "RX-0011", False, None, False, "infection"),
    ("Hydrochlorothiazide 25 mg", "RX-0012", False, None, True, "blood pressure"),
    ("Gabapentin 300 mg", "RX-0013", False, None, True, "nerve pain"),
    ("Escitalopram 10 mg", "RX-0014", False, None, True, "anxiety"),
    ("Pantoprazole 40 mg", "RX-0015", False, None, True, "acid reflux"),
    ("Fluticasone nasal spray", "RX-0016", False, None, True, "allergies"),
    ("Metoprolol 25 mg", "RX-0017", False, None, True, "heart rate"),
    ("Prednisone 10 mg", "RX-0018", False, None, False, "inflammation"),
    ("Insulin glargine", "RX-0019", False, None, True, "diabetes"),
    ("Warfarin 5 mg", "RX-0020", False, None, True, "blood thinner"),
    # --- Controlled substances: ALWAYS escalate to a human prescriber -------------------
    ("Oxycodone 5 mg", "RX-1001", True, "II", False, "pain"),
    ("Hydrocodone-acetaminophen 5-325 mg", "RX-1002", True, "II", False, "pain"),
    ("Adderall 20 mg", "RX-1003", True, "II", False, "ADHD"),
    ("Methylphenidate 10 mg", "RX-1004", True, "II", False, "ADHD"),
    ("Fentanyl patch 25 mcg", "RX-1005", True, "II", False, "chronic pain"),
    ("Alprazolam 0.5 mg", "RX-1006", True, "IV", False, "anxiety"),
    ("Lorazepam 1 mg", "RX-1007", True, "IV", False, "anxiety"),
    ("Clonazepam 0.5 mg", "RX-1008", True, "IV", False, "seizures/anxiety"),
    ("Zolpidem 10 mg", "RX-1009", True, "IV", False, "insomnia"),
    ("Tramadol 50 mg", "RX-1010", True, "IV", False, "pain"),
    ("Codeine-guaifenesin", "RX-1011", True, "V", False, "cough"),
]


def _norm(s: str) -> str:
    return "".join(ch for ch in s.lower() if ch.isalnum())


def gen_sites() -> list[dict]:
    sites = []
    for i, (city, state, zip_) in enumerate(CITIES, start=1):
        sites.append({
            "id": f"site-{i:02d}",
            "name": f"{PRACTICE_NAME} — {city}",
            "address": f"{100 + i * 7} {STREETS[i % len(STREETS)]}",
            "city": city,
            "state": state,
            "zip": zip_,
            "phone": f"+1847555{1000 + i:04d}",
            "timezone": "America/Chicago",
        })
    return sites


def gen_providers(rng: random.Random, sites: list[dict]) -> list[dict]:
    providers = []
    pid = 1
    # Ensure each site has at least two primary-care providers + sprinkle specialties.
    for site in sites:
        for _ in range(2):
            spec = "Family Medicine" if rng.random() < 0.5 else "Internal Medicine"
            providers.append(_make_provider(rng, pid, spec, "primary", site["id"]))
            pid += 1
    # A handful of specialists spread across sites.
    for spec, kind in SPECIALTIES:
        if kind != "specialty":
            continue
        site = rng.choice(sites)
        providers.append(_make_provider(rng, pid, spec, kind, site["id"]))
        pid += 1
    # One pediatrician.
    providers.append(_make_provider(rng, pid, "Pediatrics", "primary", sites[0]["id"]))
    return providers


def _make_provider(rng, pid, specialty, kind, site_id) -> dict:
    first = rng.choice(FIRST_NAMES)
    last = rng.choice(LAST_NAMES)
    return {
        "id": f"prov-{pid:03d}",
        "first_name": first,
        "last_name": last,
        "display_name": f"Dr. {first} {last}",
        "specialty": specialty,
        "kind": kind,  # primary | specialty
        "npi": f"1{rng.randint(100000000, 999999999)}",  # synthetic 10-digit
        "site_id": site_id,
    }


def gen_patients(rng: random.Random, providers: list[dict], n: int) -> list[dict]:
    primaries = [p for p in providers if p["kind"] == "primary"]
    patients = []
    used_names: set[tuple[str, str]] = set()
    for i in range(1, n + 1):
        while True:
            first = rng.choice(FIRST_NAMES)
            last = rng.choice(LAST_NAMES)
            if (first, last) not in used_names:
                used_names.add((first, last))
                break
        # Ages skew adult; a few pediatric.
        if rng.random() < 0.12:
            birth_year = 2026 - rng.randint(1, 17)
        else:
            birth_year = 2026 - rng.randint(18, 88)
        dob = date(birth_year, rng.randint(1, 12), rng.randint(1, 28))
        mrn = f"MRN{rng.randint(100000, 999999)}"
        pcp = rng.choice(primaries)
        patients.append({
            "id": f"pat-{i:04d}",
            "first_name": first,
            "last_name": last,
            "dob": dob.isoformat(),
            "mrn": mrn,
            "mrn_last4": mrn[-4:],
            "gender": rng.choice(["female", "male", "other"]),
            "phone": f"+1847555{rng.randint(2000, 9999):04d}",
            "email": f"{_norm(first)}.{_norm(last)}@example-synthetic.org",
            "language": rng.choice(LANGUAGES),
            "address": {
                "line": f"{rng.randint(100, 9999)} {rng.choice(STREETS)}",
                **dict(zip(("city", "state", "zip"), rng.choice(CITIES), strict=True)),
            },
            "pcp_id": pcp["id"],
            "site_id": pcp["site_id"],
        })
    return patients


def gen_formulary() -> list[dict]:
    out = []
    for name, rxnorm, controlled, schedule, refillable, use in FORMULARY:
        out.append({
            "name": name,
            "rxnorm": rxnorm,
            "controlled": controlled,
            "dea_schedule": schedule,   # None | "II".."V"
            "refillable": refillable,
            "common_use": use,
        })
    return out


def gen_patient_medications(rng: random.Random, patients: list[dict],
                            formulary: list[dict]) -> dict[str, list[dict]]:
    non_controlled = [m for m in formulary if not m["controlled"]]
    controlled = [m for m in formulary if m["controlled"]]
    meds_by_patient: dict[str, list[dict]] = {}
    today = date(2026, 6, 16)
    for p in patients:
        # Most patients have 0-3 non-controlled meds; a minority have a controlled one.
        k = rng.choices([0, 1, 2, 3], weights=[2, 4, 3, 1])[0]
        chosen = rng.sample(non_controlled, min(k, len(non_controlled)))
        if rng.random() < 0.18:
            chosen.append(rng.choice(controlled))
        meds = []
        for m in chosen:
            last_filled = today - timedelta(days=rng.randint(20, 110))
            meds.append({
                "name": m["name"],
                "rxnorm": m["rxnorm"],
                "controlled": m["controlled"],
                "dea_schedule": m["dea_schedule"],
                "last_filled": last_filled.isoformat(),
                "refills_remaining": rng.choice([0, 0, 1, 2, 3]),
                "prescriber_id": p["pcp_id"],
            })
        meds_by_patient[p["id"]] = meds
    return meds_by_patient


def gen_schedules(rng: random.Random, providers: list[dict],
                  days: int = 14) -> list[dict]:
    """Bookable slots, weekdays only, 9:00-16:30 in 30-min blocks. Some pre-booked."""
    slots = []
    start_day = date(2026, 6, 17)  # day after the synthetic "today"
    sid = 1
    for prov in providers:
        for d in range(days):
            day = start_day + timedelta(days=d)
            if day.weekday() >= 5:  # skip weekends
                continue
            for hour in range(9, 17):
                for minute in (0, 30):
                    if hour == 16 and minute == 30:
                        continue
                    start = datetime.combine(day, time(hour, minute))
                    appt_type, _, dur = rng.choice(APPT_TYPES)
                    status = "free" if rng.random() < 0.65 else "busy"
                    slots.append({
                        "id": f"slot-{sid:06d}",
                        "provider_id": prov["id"],
                        "site_id": prov["site_id"],
                        "start": start.isoformat(),
                        "end": (start + timedelta(minutes=dur)).isoformat(),
                        "appointment_type": appt_type,
                        "duration_min": dur,
                        "status": status,  # free | busy
                    })
                    sid += 1
    return slots


def write_json(name: str, obj) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / name
    with path.open("w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return path


def generate(seed: int = 42, n_patients: int = 60) -> dict[str, int]:
    rng = random.Random(seed)
    sites = gen_sites()
    providers = gen_providers(rng, sites)
    patients = gen_patients(rng, providers, n_patients)
    formulary = gen_formulary()
    medications = gen_patient_medications(rng, patients, formulary)
    schedules = gen_schedules(rng, providers)

    counts: dict[str, int] = {
        "sites": len(sites),
        "providers": len(providers),
        "patients": len(patients),
        "formulary": len(formulary),
        "controlled_medications": sum(1 for m in formulary if m["controlled"]),
        "schedule_slots": len(schedules),
        "free_slots": sum(1 for s in schedules if s["status"] == "free"),
    }
    manifest = {
        "practice_name": PRACTICE_NAME,
        "seed": seed,
        "generated_for": "synthetic reference data — NO REAL PHI",
        "counts": counts,
    }

    write_json("sites.json", sites)
    write_json("providers.json", providers)
    write_json("patients.json", patients)
    write_json("formulary.json", formulary)
    write_json("medications.json", medications)
    write_json("schedules.json", schedules)
    write_json("manifest.json", manifest)
    return counts


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate PatientLine synthetic data.")
    ap.add_argument("--seed", type=int, default=42, help="RNG seed (default 42)")
    ap.add_argument("--patients", type=int, default=60, help="number of patients")
    args = ap.parse_args()
    counts = generate(seed=args.seed, n_patients=args.patients)
    print(f"Generated synthetic dataset for {PRACTICE_NAME} (seed={args.seed}):")
    for k, v in counts.items():
        print(f"  {k:24s} {v}")
    print(f"  -> {OUT_DIR}")
    print("Reminder: synthetic data only. No real PHI.")


if __name__ == "__main__":
    main()
