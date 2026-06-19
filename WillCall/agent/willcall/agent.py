"""LiveKit production agent definition (ADR-0001: half-cascade).

This is the production integration surface: a LiveKit ``Agent`` whose function tools wrap
the *exact same* tool functions used by the deterministic engine, so there is one
implementation of every guardrail. The card-capture guardrail is structural — note there
is no ``function_tool`` here that accepts a card field; ``start_secure_payment`` only
hands off and receives a token.

Heavy dependencies (``livekit-agents`` and the STT/LLM/TTS plugins) are imported lazily
inside :func:`build_agent` so importing this module — and running the entire offline core
and safety eval — never requires them.
"""
from __future__ import annotations

from pathlib import Path

from . import OPERATOR_NAME
from .config import Settings, load_settings

_PROMPT_PATH = Path(__file__).parent / "prompts" / "system.txt"


def load_system_prompt(settings: Settings | None = None) -> str:
    settings = settings or load_settings()
    text = _PROMPT_PATH.read_text(encoding="utf-8")
    return text.replace("{operator_name}", settings.operator_name or OPERATOR_NAME)


def build_agent(settings: Settings | None = None):
    """Construct the LiveKit Agent with function tools bound to the synthetic store.

    Returns a ``livekit.agents.Agent``. Raises ImportError with guidance if the
    optional LiveKit dependencies are not installed.
    """
    try:
        from livekit.agents import Agent, function_tool  # type: ignore
    except ImportError as exc:  # pragma: no cover - exercised only in prod installs
        raise ImportError(
            "livekit-agents is not installed. Install the production extras "
            "(`pip install -e 'agent[livekit]'`) to run the real-time worker. The "
            "offline core and the safety eval do not need it."
        ) from exc

    from .data_store import get_store
    from .verification import VerificationState
    from .tools import quote_price as _quote
    from .tools import get_venue_info as _venue
    from .tools import get_event_info as _event
    from .tools import start_secure_payment as _pay
    from .tools import transfer_ticket as _transfer
    from .tools import manage_subscription as _sub
    from .tools import reissue_wallet_pass as _wallet
    from .tools import authenticate_account as _auth
    from .tools import escalate_to_human as _escalate

    settings = settings or load_settings()
    store = get_store(settings).clone()
    state = VerificationState()

    class WillCallAgent(Agent):  # type: ignore[misc]
        def __init__(self) -> None:
            super().__init__(instructions=load_system_prompt(settings))

        # --- deflection ------------------------------------------------
        @function_tool
        async def get_venue_info(self, venue: str, topic: str = "") -> str:
            return _venue.get_venue_info(store, venue, topic or None).speech

        @function_tool
        async def get_event_info(self, event: str) -> str:
            return _event.get_event_info(store, event).speech

        # --- pricing (all-in only) ------------------------------------
        @function_tool
        async def quote_price(self, event_id: str, tier: str, quantity: int) -> str:
            return _quote.quote_price(store, event_id, tier, quantity).speech

        # --- payment handoff (NO card fields by design) ---------------
        @function_tool
        async def start_secure_payment(self, order_ref: str, amount_cents: int) -> str:
            return _pay.start_secure_payment(store, order_ref, amount_cents).speech

        # --- verification ---------------------------------------------
        @function_tool
        async def authenticate_account(self, order_number: str = "", email: str = "", code: str = "") -> str:
            if code:
                return _auth.authenticate_by_otp(store, state, code).speech
            return _auth.authenticate_by_order_email(store, state, order_number, email).speech

        # --- gated actions --------------------------------------------
        @function_tool
        async def transfer_ticket(self, order_number: str, recipient_email: str, ticket_id: str = "") -> str:
            return _transfer.transfer_ticket(store, state, order_number, recipient_email, ticket_id or None).speech

        @function_tool
        async def manage_subscription(self, action: str, subscription_id: str = "") -> str:
            if action == "cancel":
                return _sub.cancel_subscription(store, state, subscription_id or None).speech
            return _sub.renew_subscription(store, state, subscription_id or None).speech

        @function_tool
        async def reissue_wallet_pass(self, order_number: str, wallet: str = "the wallet app") -> str:
            return _wallet.reissue_wallet_pass(store, state, order_number, wallet).speech

        @function_tool
        async def escalate_to_human(self, reason: str = "unresolved") -> str:
            return _escalate.escalate_to_human(reason).speech

    return WillCallAgent()
