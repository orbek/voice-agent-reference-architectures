"""Configuration. Env-driven with safe local defaults; no secrets in code.

Nothing here is required to run the offline core or the eval — every value has a
default. The provider keys (STT/LLM/TTS, LiveKit, SIP) are only read by the LiveKit
worker in ``session.py`` and are intentionally absent in the default/test path.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass
class Settings:
    operator_name: str = field(default_factory=lambda: _env("WILLCALL_OPERATOR", "Apex Live"))
    data_dir: Path = field(
        default_factory=lambda: Path(_env("WILLCALL_DATA_DIR", str(_REPO_ROOT / "data" / "synthetic")))
    )
    runtime_dir: Path = field(
        default_factory=lambda: Path(_env("WILLCALL_RUNTIME_DIR", str(_REPO_ROOT / "runtime")))
    )
    # Whether telemetry/transcripts may be written to disk at all (always redacted).
    persist_transcripts: bool = field(
        default_factory=lambda: _env("WILLCALL_PERSIST", "1") == "1"
    )
    # Latency budget components (ms) — synthetic, see docs/latency-budget.md.
    stt_budget_ms: int = 220
    llm_budget_ms: int = 400
    tts_budget_ms: int = 180

    # --- production-only (LiveKit worker); empty by default ---
    livekit_url: str = field(default_factory=lambda: _env("LIVEKIT_URL", ""))
    livekit_api_key: str = field(default_factory=lambda: _env("LIVEKIT_API_KEY", ""))
    livekit_api_secret: str = field(default_factory=lambda: _env("LIVEKIT_API_SECRET", ""))

    @property
    def latency_budget_ms(self) -> int:
        return self.stt_budget_ms + self.llm_budget_ms + self.tts_budget_ms


def load_settings() -> Settings:
    return Settings()
