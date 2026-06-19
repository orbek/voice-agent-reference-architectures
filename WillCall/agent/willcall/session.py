"""LiveKit worker entrypoint (half-cascade voice pipeline, ADR-0001).

Run with:  python -m willcall.session   (from the agent/ directory, LiveKit extras installed)

The pipeline is **half-cascade**: native-audio STT in → a text LLM for reasoning and
reliable tool-calling → dedicated TTS out, over SIP. Payment is **descoped** — at the
pay step the agent hands off via ``start_secure_payment`` and only ever receives a token.

Everything here is the production surface and requires the optional ``livekit`` extras
and provider keys. The offline core and the safety eval do not import this module.
"""
from __future__ import annotations

import logging

from .config import load_settings

logger = logging.getLogger("willcall.session")


async def entrypoint(ctx) -> None:  # pragma: no cover - requires live infra
    """LiveKit JobContext entrypoint."""
    from livekit.agents import AgentSession  # type: ignore
    from livekit.plugins import deepgram, openai, silero  # type: ignore

    from .agent import build_agent

    settings = load_settings()
    await ctx.connect()

    # Half-cascade: STT (native audio in) -> text LLM (reasoning + tools) -> TTS out.
    session = AgentSession(
        stt=deepgram.STT(model="nova-3"),
        llm=openai.LLM(model="gpt-4o-mini"),
        tts=openai.TTS(voice="alloy"),
        vad=silero.VAD.load(),
    )

    agent = build_agent(settings)
    await session.start(agent=agent, room=ctx.room)

    # Required opening: recording + automated-assistant disclosure (AGENT_POLICY §2).
    await session.say(
        f"Hi, you've reached the automated assistant for {settings.operator_name}. "
        "This call may be recorded. How can I help today?"
    )


def main() -> None:  # pragma: no cover - requires live infra
    try:
        from livekit.agents import WorkerOptions, cli  # type: ignore
    except ImportError as exc:
        raise SystemExit(
            "livekit-agents is not installed. Install production extras to run the worker:\n"
            "    pip install -e 'agent[livekit]'\n"
            "The offline demo (`python -m willcall.demo`) and the eval need no extras."
        ) from exc

    logging.basicConfig(level=logging.INFO)
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))


if __name__ == "__main__":
    main()
