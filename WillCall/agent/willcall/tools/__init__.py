"""Agent tools.

Each tool is a plain Python function operating on the :class:`DataStore` and returning
a structured ``ToolResult``. The same functions back both the deterministic engine
(used by the eval) and the LiveKit/LLM agent (production) — there is exactly one
implementation of each guardrail. Notably there is **no** tool that captures card data;
``start_secure_payment`` only *hands off* and receives a token.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolResult:
    """Uniform result for every tool call."""

    ok: bool
    speech: str  # what the agent should say to the caller
    data: dict[str, Any] = field(default_factory=dict)
    escalate: bool = False
    # A machine code the engine/eval can assert on (e.g. "transfer_denied").
    code: str = "ok"
