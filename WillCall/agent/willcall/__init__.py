"""WillCall — a PCI-aware event-ticketing voice agent (reference architecture).

The package is import-safe with only the standard library: the conversational
core, pricing, redaction, payment boundary, and tools have no third-party
dependencies. LiveKit / LLM / STT / TTS integration lives in ``agent.py`` and
``session.py`` and imports its heavy dependencies lazily so the rest of the
package (and the whole safety eval) runs offline.
"""

import pathlib as _pathlib
import sys as _sys

# Make the repo root importable regardless of CWD so the sibling top-level packages
# `payment` (descoped capture) and `agent` resolve whether you run from the repo root
# (`python -m agent.willcall.demo`) or from agent/ (`python -m willcall.demo`).
_REPO_ROOT = _pathlib.Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_REPO_ROOT))

__version__ = "0.1.0"
OPERATOR_NAME = "Apex Live"
