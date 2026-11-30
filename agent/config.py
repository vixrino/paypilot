"""Runtime settings that must not pull in smolagents (the offline and in-browser builds run without it)."""

from __future__ import annotations

import os

MODEL_ID = os.environ.get("PAYPILOT_MODEL", "anthropic/claude-sonnet-5-5")


def has_api_key() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))
