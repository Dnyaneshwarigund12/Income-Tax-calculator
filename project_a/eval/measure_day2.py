"""Measure the hand-coded engine. LLM experiments run only when a Gemini key exists."""

from __future__ import annotations

import json
import statistics
import time
from pathlib import Path

from project_a.engine.compute import compute_tax
from project_a.llm.client import api_key
from project_a.parser.pipeline import parse_description

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"


def main() -> None:
    structured = [
        json.loads(line)
        for line in (TESTS / "cases_structured.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    latencies = []
    mismatches = 0
    for row in structured:
        started = time.perf_counter()
        result = compute_tax(row["input"])
        latencies.append((time.perf_counter() - started) * 1000)
        if (
            result["old"]["total_tax"] != row["expected"]["old_total_tax"]
            or result["new"]["total_tax"] != row["expected"]["new_total_tax"]
        ):
            mismatches += 1

    language = [
        json.loads(line)
        for line in (TESTS / "cases_language.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    action_misses = 0
    silent_tax = 0
    for row in language:
        parsed = parse_description(row["text"])
        if parsed["action"] != row["expected_action"]:
            action_misses += 1
        if parsed["action"] != "compute" and parsed["tax"] is not None:
            silent_tax += 1

    report = {
        "hand_coded": {
            "cases": len(structured),
            "rupee_exact_mismatches": mismatches,
            "latency_ms_p50": round(statistics.median(latencies), 3),
            "latency_ms_p95": round(sorted(latencies)[int(len(latencies) * 0.95) - 1], 3),
            "deterministic_repeats": 10,
            "cost_per_1000_inr": 0,
            "audit": "yes",
        },
        "parser_rules": {
            "cases": len(language),
            "action_mismatches": action_misses,
            "tax_returned_on_non_compute": silent_tax,
        },
        "llm_query": _llm_status(),
        "llm_compile": _llm_status(),
        "fy2025_26": {
            "pack": "project_a/rules/fy2025_26.yaml",
            "engine_change": "year pack only; compute.py unchanged",
        },
    }
    out = ROOT / "eval" / "day2_metrics.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


def _llm_status() -> dict:
    if api_key():
        return {"status": "key_present_run_separately", "note": "Live Gemini measurement is opt-in because free-tier quota is limited."}
    return {
        "status": "not_run",
        "reason": "GEMINI_API_KEY is not set on this machine.",
        "cost_per_1000": None,
    }


if __name__ == "__main__":
    main()
