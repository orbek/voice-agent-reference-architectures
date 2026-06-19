"""The descoped payment boundary.

This package is the seam where, in a real deployment, capture is delegated to a
**PCI-validated provider** over a channel-separated / DTMF path. In this repo it is a
reference stub: it returns synthetic **tokens** and has *no* code path that accepts,
generates, or returns a card number (PAN). See ``descoped_capture.py``.
"""
