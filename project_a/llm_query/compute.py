"""Ask Gemini to compute tax from rule text. Do not call the hand-coded engine."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from project_a.llm.client import generate

RULE_TEXT = {
    "2024-25": Path(__file__).resolve().parents[1] / "sources" / "fy2024_25_rules.txt",
    "2025-26": Path(__file__).resolve().parents[1] / "sources" / "fy2025_26_rules.txt",
}


def compute_with_llm(structured: dict[str, Any], *, model: str | None = None) -> dict[str, Any]:
    tax_year = structured.get("tax_year", "2024-25")
    rules = RULE_TEXT[tax_year].read_text(encoding="utf-8")
    prompt = (
        "You are computing Indian salaried income tax. Use only the rule text. "
        "Return JSON only with integer rupee fields old_total_tax, new_total_tax, "
        "recommended_regime. Do not call any external calculator.\n\n"
        f"RULES:\n{rules}\n\nINPUT:\n{json.dumps(structured)}"
    )
    raw = generate(prompt, model=model)
    parsed = _json(raw["text"])
    return {"implementation": "llm_query", "model_output": parsed, "llm": raw}


def _json(text: str) -> dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("LLM tax response was not JSON")
    return json.loads(text[start : end + 1])
