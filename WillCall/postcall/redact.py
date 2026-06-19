"""Strip PAN/PII from a transcript before it is ever stored (COMPLIANCE §10)."""
from __future__ import annotations

from agent.willcall.redaction import redact


def redact_transcript(lines: list[str]) -> tuple[list[str], int, int]:
    """Redact a list of transcript lines. Returns (clean_lines, pan_count, pii_count)."""
    clean: list[str] = []
    pan_total = 0
    pii_total = 0
    for line in lines:
        r = redact(line)
        clean.append(r.text)
        pan_total += r.pan_count
        pii_total += r.pii_count
    return clean, pan_total, pii_total
