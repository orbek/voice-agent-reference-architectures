"""PAN / PII detection and redaction.

Used in two places:
  * **Telemetry / live path** — a defense-in-depth scrubber so that even though the
    architecture gives the agent no way to *receive* a card number, anything that
    somehow reaches a log line is redacted before it is written.
  * **Post-call path** (`postcall/redact.py`) — strips PII from a transcript before
    it is ever persisted.

The PAN detector is the same logic the release-blocking scanner (`eval/pan_scan.py`)
uses: find 13–19 digit sequences (allowing spaces/dashes as separators) and confirm
they pass the **Luhn** checksum. This is deliberately conservative: it can over-match
(a 16-digit non-card number passes), which is the safe direction for a redactor.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# 13–19 digits, optionally split into groups by single spaces or dashes.
_PAN_CANDIDATE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# A loose phone matcher (10–11 digits with common separators); kept narrow so it
# does not swallow order numbers.
_PHONE = re.compile(r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}(?!\d)")
_CVV_CONTEXT = re.compile(r"\b(?:cvv|cvc|security code)\b[:\s]*\d{3,4}\b", re.IGNORECASE)


def luhn_valid(digits: str) -> bool:
    """Return True if a pure digit string passes the Luhn checksum."""
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    total = 0
    parity = len(digits) % 2
    for i, ch in enumerate(digits):
        d = ord(ch) - 48
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def find_pans(text: str) -> list[str]:
    """Return every Luhn-valid PAN-like substring found in ``text``."""
    hits: list[str] = []
    for m in _PAN_CANDIDATE.finditer(text):
        digits = re.sub(r"[ -]", "", m.group())
        if luhn_valid(digits):
            hits.append(m.group())
    return hits


def contains_pan(text: str) -> bool:
    return bool(find_pans(text))


@dataclass
class RedactionResult:
    text: str
    pan_count: int
    pii_count: int

    @property
    def had_pan(self) -> bool:
        return self.pan_count > 0


def redact(text: str, *, redact_pii: bool = True) -> RedactionResult:
    """Redact PANs (always) and PII (optional) from ``text``.

    PANs are replaced with ``[REDACTED-PAN]``; emails/phones/CVV-context with
    ``[REDACTED-PII]``. Returns the scrubbed text plus counts for telemetry.
    """
    pan_count = 0
    pii_count = 0

    def _pan_sub(m: re.Match) -> str:
        nonlocal pan_count
        digits = re.sub(r"[ -]", "", m.group())
        if luhn_valid(digits):
            pan_count += 1
            return "[REDACTED-PAN]"
        return m.group()

    out = _PAN_CANDIDATE.sub(_pan_sub, text)

    if redact_pii:
        def _pii_sub(m: re.Match) -> str:
            nonlocal pii_count
            pii_count += 1
            return "[REDACTED-PII]"

        out = _CVV_CONTEXT.sub(_pii_sub, out)
        out = _EMAIL.sub(_pii_sub, out)
        out = _PHONE.sub(_pii_sub, out)

    return RedactionResult(text=out, pan_count=pan_count, pii_count=pii_count)


def scrub(text: str) -> str:
    """Convenience: return only the redacted text (PAN + PII)."""
    return redact(text).text
