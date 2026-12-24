"""Thin Gemini wrapper. The tax engine never imports this module."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any


DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def _load_local_env() -> None:
    """Load D:\\FireAI\\.env without overriding variables already set in the process."""
    if os.environ.get("FIREAI_SKIP_DOTENV") == "1" or not ENV_FILE.exists():
        return
    for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        if name.startswith("$env:"):
            name = name[5:]
        value = value.strip().strip('"').strip("'")
        if name and value and name not in os.environ:
            os.environ[name] = value


class LlmUnavailable(RuntimeError):
    """Raised when no Gemini API key is configured."""


def api_key() -> str | None:
    _load_local_env()
    return (
        os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
        or os.environ.get("GOOGLE_GENAI_API_KEY")
    )


def generate(prompt: str, *, model: str | None = None) -> dict[str, Any]:
    key = api_key()
    if not key:
        raise LlmUnavailable(
            "Set GEMINI_API_KEY to run Gemini extraction or the LLM tax experiments."
        )
    from google import genai

    client = genai.Client(api_key=key)
    started = time.perf_counter()
    response = client.models.generate_content(
        model=model or DEFAULT_MODEL,
        contents=prompt,
        config={"temperature": 0},
    )
    elapsed_ms = (time.perf_counter() - started) * 1000
    usage = getattr(response, "usage_metadata", None)
    return {
        "text": getattr(response, "text", "") or "",
        "model": model or DEFAULT_MODEL,
        "latency_ms": round(elapsed_ms, 2),
        "prompt_tokens": getattr(usage, "prompt_token_count", None),
        "output_tokens": getattr(usage, "candidates_token_count", None),
    }
