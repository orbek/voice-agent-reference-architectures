"""LiveKit AgentSession wiring — the live half-cascade voice worker (ADR-0001).

Pipeline: native-audio in -> BAA-eligible STT -> text LLM -> BAA-eligible TTS, over SIP.
This module is import-guarded: the deterministic brain (policy engine + tools) has no
third-party dependency and powers the eval/tests, while the LiveKit runtime and provider
plugins are required ONLY to actually answer phone calls.

Running locally requires a LiveKit dev setup and BAA-covered provider keys (use non-PHI
test keys for development — README quickstart). In `mode=production` the config refuses
to start unless every PHI hop is BAA-covered and in-scope (config.require_valid()).

    cd agent && python -m patientline.session
"""

from __future__ import annotations

import logging
import sys

from .agent import build_agent_spec, system_prompt
from .config import AgentConfig

log = logging.getLogger("patientline.session")


def _require_runtime():
    try:
        import livekit.agents  # noqa: F401
        return livekit.agents
    except Exception as exc:  # pragma: no cover - exercised only with the live extra
        raise SystemExit(
            "The live worker needs the LiveKit Agents runtime and BAA-eligible provider "
            "plugins. Install the 'live' extra (see agent/pyproject.toml) and configure "
            "BAA-covered, in-scope endpoints. The deterministic brain, eval, and tests "
            "run WITHOUT this — try `python eval/run_eval.py`.\n"
            f"(import error: {exc})"
        ) from exc


def build_session(config: AgentConfig | None = None):
    """Construct the LiveKit AgentSession with the half-cascade stack.

    Kept thin and behind the runtime guard. The provider plugins below are placeholders
    for BAA-eligible, in-scope services (ADR-0003/0004/0008) — wire concrete plugins via
    the 'live' extra. We intentionally do not hardcode a specific vendor here.
    """
    agents = _require_runtime()
    config = config or AgentConfig.from_env()
    config.require_valid()  # refuse to start a non-compliant production PHI path

    spec = build_agent_spec(config)
    log.info("Starting PatientLine worker for %s (mode=%s)",
             config.practice_name, config.mode)

    # The concrete STT/LLM/TTS plugin construction lives behind the 'live' extra. We
    # surface the agent spec + guardrails; a deployer binds BAA-eligible plugins here.
    agent = agents.Agent(instructions=spec["instructions"])  # type: ignore[attr-defined]
    return agent, spec


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    config = AgentConfig.from_env()
    problems = config.validate()
    if problems:
        print("Configuration is not compliant for a real PHI path:")
        for p in problems:
            print("  -", p)
        print("\nThis is expected for a synthetic/local reference run. Set PL_MODE and "
              "the PL_BAA_* flags only when wiring real BAA-covered endpoints.")
    print("PatientLine — system prompt preview:\n")
    print(system_prompt(config.practice_name))
    print("\nTo answer real (synthetic) calls, install the 'live' extra and a LiveKit "
          "dev setup, then run this module. The safety brain is fully exercised offline "
          "by `python eval/run_eval.py`.")
    # Only attempt to construct the live session if the runtime is present.
    try:
        import livekit.agents  # noqa: F401
    except Exception:
        sys.exit(0)
    build_session(config)


if __name__ == "__main__":
    main()
