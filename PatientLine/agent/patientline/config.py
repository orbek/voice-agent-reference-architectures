"""Provider configuration — the five-BAA problem made explicit (ADR-0008).

Every PHI hop in the voice pipeline must land on a BAA-covered, in-scope endpoint:
telephony + STT + LLM + TTS + platform. This module declares those slots as
configuration, each annotated with `requires_baa=True` and (for STT/LLM) an expectation
of zero data retention. No real keys are committed; defaults are clearly-labeled
placeholders for synthetic/local use.

`AgentConfig.from_env()` reads provider selections from the environment. In
`mode="production"` the config REFUSES to validate unless every PHI slot is explicitly
marked BAA-covered — a code-level expression of "a signed BAA only covers in-scope
services; using an out-of-scope service for PHI is a breach even with a BAA in place"
(COMPLIANCE §1.2). For local synthetic runs use `mode="synthetic"` (the default).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class ProviderSlot:
    """One PHI hop. `baa_covered` must be True for any real (even synthetic-on-real-infra)
    deployment; `zero_retention` matters most for STT and LLM."""

    layer: str                  # telephony | stt | llm | tts | platform | storage
    provider: str               # e.g. "<baa-eligible-stt>"
    requires_baa: bool = True
    baa_covered: bool = False
    zero_retention: bool = False
    in_scope_service: bool = False  # the named service is within the BAA's declared scope
    notes: str = ""

    def is_compliant(self) -> bool:
        if not self.requires_baa:
            return True
        return self.baa_covered and self.in_scope_service


@dataclass
class AgentConfig:
    practice_name: str = "Lakeshore Medical Group"
    mode: str = "synthetic"     # synthetic | production
    # Half-cascade slots (ADR-0001): native-audio in -> text LLM -> TTS out.
    slots: dict[str, ProviderSlot] = field(default_factory=dict)

    @staticmethod
    def _default_slots() -> dict[str, ProviderSlot]:
        return {
            "telephony": ProviderSlot(
                "telephony", os.getenv("PL_TELEPHONY", "<baa-eligible-sip-trunk>"),
                notes="SIP trunk. PHI in the audio stream; BAA required."),
            "stt": ProviderSlot(
                "stt", os.getenv("PL_STT", "<baa-eligible-medical-stt>"),
                zero_retention=True,
                notes="Medical-tuned ASR; drug-name accuracy prioritized (ADR-0003)."),
            "llm": ProviderSlot(
                "llm", os.getenv("PL_LLM", "<baa-eligible-zdr-llm>"),
                zero_retention=True,
                notes="HIPAA-eligible text LLM under BAA w/ zero data retention (ADR-0004)."),
            "tts": ProviderSlot(
                "tts", os.getenv("PL_TTS", "<baa-eligible-tts>"),
                notes="Calm, clear clinical voice; BAA-gated (ADR-0003-companion)."),
            "platform": ProviderSlot(
                "platform", os.getenv("PL_PLATFORM", "self-hosted-livekit"),
                notes="LiveKit Agents (framework, ADR-0002); platform itself touches media."),
            "storage": ProviderSlot(
                "storage", os.getenv("PL_STORAGE", "<encrypted-baa-store>"),
                notes="Encrypted-at-rest transcript/record store w/ retention (ADR-0005)."),
        }

    @classmethod
    def from_env(cls) -> AgentConfig:
        cfg = cls(
            practice_name=os.getenv("PL_PRACTICE_NAME", "Lakeshore Medical Group"),
            mode=os.getenv("PL_MODE", "synthetic"),
            slots=cls._default_slots(),
        )
        # Allow marking slots BAA-covered via env (e.g. PL_BAA_LLM=1) for a real run.
        for layer, slot in cfg.slots.items():
            if os.getenv(f"PL_BAA_{layer.upper()}") == "1":
                slot.baa_covered = True
                slot.in_scope_service = True
        return cfg

    def validate(self) -> list[str]:
        """Return a list of compliance problems. Empty == OK to start in this mode."""
        problems: list[str] = []
        if self.mode == "synthetic":
            return problems  # synthetic/local: placeholders are fine, no real PHI flows
        for layer, slot in self.slots.items():
            if not slot.is_compliant():
                problems.append(
                    f"PHI hop '{layer}' ({slot.provider}) is not BAA-covered/in-scope; "
                    f"refusing to handle PHI in mode={self.mode}.")
        return problems

    def require_valid(self) -> None:
        problems = self.validate()
        if problems:
            raise RuntimeError(
                "Refusing to start: unmet BAA requirements (COMPLIANCE §1.2):\n  - "
                + "\n  - ".join(problems))

    def phi_hops(self) -> list[ProviderSlot]:
        return [s for s in self.slots.values() if s.requires_baa]
