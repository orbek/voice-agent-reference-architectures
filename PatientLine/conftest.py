"""Pytest/eval path setup.

Makes the in-repo packages importable without an install step:
- repo root on sys.path  -> `integrations`, `postcall`, `eval`, `data`
- `agent/` on sys.path    -> `patientline`
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for p in (ROOT, ROOT / "agent"):
    sp = str(p)
    if sp not in sys.path:
        sys.path.insert(0, sp)
