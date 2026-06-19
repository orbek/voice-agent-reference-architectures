"""Agent definition — system prompt + the guardrail contract surfaced to the LLM.

The prompt restates the guardrails for the model's benefit, but they are independently
enforced by the PolicyEngine and the tools (the prompt is the *second* line of defense,
AGENT_POLICY §10/§11). This module is import-safe with no third-party deps; the live
LiveKit `Agent` subclass is constructed in `session.py` only when the runtime is present.
"""

from __future__ import annotations

from pathlib import Path

from .config import AgentConfig

_PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "system_prompt.txt"


def system_prompt(practice_name: str = "Lakeshore Medical Group") -> str:
    template = _PROMPT_PATH.read_text(encoding="utf-8")
    return template.replace("{practice_name}", practice_name)


# The tool contract advertised to the LLM. Note there is deliberately NO 'approve_refill'
# tool — approval is not an action this agent can take (COMPLIANCE §5).
TOOL_CONTRACT = [
    "verify_identity",
    "classify_intent",
    "find_availability",
    "book_appointment",
    "submit_refill_request",   # request only — never approves
    "escalate_to_human",
]


def build_agent_spec(config: AgentConfig | None = None) -> dict:
    """A framework-agnostic description of the agent (prompt + tools + guardrails)."""
    config = config or AgentConfig()
    return {
        "practice_name": config.practice_name,
        "instructions": system_prompt(config.practice_name),
        "tools": list(TOOL_CONTRACT),
        "guardrails": [
            "no_phi_before_verification",
            "no_clinical_advice",
            "no_refill_approval",
            "controlled_substances_always_escalate",
            "emergency_immediate_routing",
            "minimum_necessary",
        ],
    }
