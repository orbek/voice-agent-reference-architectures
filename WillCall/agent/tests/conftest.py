"""Pytest fixtures + path setup so tests run from anywhere (repo root or agent/)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from agent.willcall.config import load_settings  # noqa: E402
from agent.willcall.data_store import get_store  # noqa: E402


@pytest.fixture(scope="session")
def store():
    return get_store(load_settings())


@pytest.fixture
def call_store(store):
    return store.clone()
