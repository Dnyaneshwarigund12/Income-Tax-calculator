"""Compile a year pack from rule text. A person must review the output before use."""

from __future__ import annotations

import json
from pathlib import Path

from project_a.llm.client import generate

ROOT = Path(__file__).resolve().parents[1]


def compile_year(tax_year: str, *, model: str | None = None) -> dict:
    source = ROOT / "sources" / f"fy{tax_year.replace('-', '_')}_rules.txt"
    prompt = (
        "Convert the tax rule text into JSON for a salaried engine. "
        "Include tax_year, assessment_year, standard_deduction, hra, caps, cess_rate, "
        "rebate, old_slabs, new_slabs and surcharge. Use numbers, not prose. "
        "Return JSON only.\n\n"
        + source.read_text(encoding="utf-8")
    )
    raw = generate(prompt, model=model)
    start = raw["text"].find("{")
    end = raw["text"].rfind("}")
    compiled = json.loads(raw["text"][start : end + 1])
    out = ROOT / "llm_compile" / f"raw_fy{tax_year.replace('-', '_')}.json"
    out.write_text(json.dumps({"compiled": compiled, "llm": raw}, indent=2), encoding="utf-8")
    return {"path": str(out), "compiled": compiled, "llm": raw}
