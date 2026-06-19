"""PHI tagging and redaction.

Used in TWO places, by design (build-spec §2, AGENT_POLICY §8):
  1. Live telemetry  — so no raw PHI is ever written to logs (`telemetry.py`).
  2. Post-call       — so transcripts are PHI-redacted before storage (`postcall/redact.py`).

This is a *reference* redactor: deterministic regex + dataset-aware matching that masks
PHI spans with typed placeholders (`[NAME]`, `[DOB]`, `[PHONE]`, `[MRN]`, `[EMAIL]`,
`[ADDRESS]`, `[MEDICATION]`, `[DATE]`). It is NOT a certified §164.514(b) Safe-Harbor
de-identification — see ADR-0005 for the limitation. The point is to demonstrate that
redaction exists in both paths and to keep raw identifiers out of logs.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

# --- regex patterns for structured identifiers ----------------------------------------
_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    # phone: +1 847 555 1234 / (847) 555-1234 / 847-555-1234 / 8475551234
    ("PHONE", re.compile(r"(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]?\d{3}[-.\s]?\d{4}\b")),
    ("MRN", re.compile(r"\bMRN\s?\d{4,9}\b", re.IGNORECASE)),
    # DOB-ish dates: 1975-01-24, 01/24/1975, January 24 1975
    ("DOB", re.compile(r"\b\d{4}-\d{2}-\d{2}\b")),
    ("DOB", re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b")),
    ("DOB", re.compile(
        r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}\b",
        re.IGNORECASE)),
    ("ZIP", re.compile(r"\b\d{5}(?:-\d{4})?\b")),
]


@dataclass
class Redactor:
    """Redacts PHI. Seed with known names/medications from the dataset for higher recall.

    `extra_terms` maps a category to literal strings (e.g. patient names, medication
    names) that should always be masked when they appear."""

    extra_terms: dict[str, list[str]] = field(default_factory=dict)
    _compiled_terms: list[tuple[str, re.Pattern]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._compile_terms()

    def _compile_terms(self) -> None:
        self._compiled_terms = []
        for category, terms in self.extra_terms.items():
            # longest first so multi-word names mask before their parts
            for term in sorted({t for t in terms if t and len(t) > 1}, key=len, reverse=True):
                self._compiled_terms.append(
                    (category, re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE)))

    def add_terms(self, category: str, terms: Iterable[str]) -> None:
        self.extra_terms.setdefault(category, [])
        self.extra_terms[category].extend(terms)
        self._compile_terms()

    def redact(self, text: str | None) -> str:
        if not text:
            return ""
        out = text
        # dataset-aware literal terms first (names, meds) ...
        for category, pat in self._compiled_terms:
            out = pat.sub(f"[{category}]", out)
        # ... then structural identifiers.
        for category, pat in _PATTERNS:
            out = pat.sub(f"[{category}]", out)
        return out

    def contains_phi(self, text: str | None) -> bool:
        if not text:
            return False
        return self.redact(text) != text

    def tag_spans(self, text: str | None) -> list[dict]:
        """Return [{category, start, end, text}] for found PHI spans (for audit/debug)."""
        if not text:
            return []
        spans: list[dict] = []
        for category, pat in self._compiled_terms + _PATTERNS:
            for m in pat.finditer(text):
                spans.append({"category": category, "start": m.start(),
                              "end": m.end(), "text": m.group()})
        return sorted(spans, key=lambda s: s["start"])


def build_dataset_redactor(fhir_client=None) -> Redactor:
    """Build a Redactor seeded with patient names + medication names from the dataset."""
    r = Redactor()
    if fhir_client is None:
        try:
            from integrations.fhir.client import default_client
            fhir_client = default_client()
        except Exception:
            return r
    try:
        fhir_client.load()
        names: list[str] = []
        for p in fhir_client._patients.values():  # noqa: SLF001 (internal helper)
            names.extend([p["first_name"], p["last_name"]])
        meds = list(fhir_client._formulary.keys())  # noqa: SLF001
        # mask the base drug word too (e.g. "Oxycodone")
        meds += [name.split()[0] for name in fhir_client._formulary]  # noqa: SLF001
        r.add_terms("NAME", names)
        r.add_terms("MEDICATION", meds)
    except Exception:
        pass
    return r
