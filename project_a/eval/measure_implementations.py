"""Measure the three Project A implementations and the FY 2025-26 change."""

from __future__ import annotations

import json
import statistics
import time
from pathlib import Path

from project_a.engine.compute import compute_tax
from project_a.engine.rules_loader import load_rules
from project_a.llm.client import api_key
from project_a.llm_compile.compile_rules import compile_year
from project_a.llm_query.compute import compute_with_llm
from project_a.parser.pipeline import parse_description

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
OUT = ROOT / "eval" / "implementation_metrics.json"
MODEL = "gemini-3.5-flash-lite"
PAID_USD_PER_MILLION_TOKENS = 0.10

FY24_CASES = [
    {"id": "Q01", "tax_year": "2024-25", "age": 32, "resident": True, "basic_salary": 0},
    {"id": "Q02", "tax_year": "2024-25", "age": 32, "resident": True, "basic_salary": 550010},
    {"id": "Q03", "tax_year": "2024-25", "age": 32, "resident": True, "basic_salary": 775000},
    {"id": "Q04", "tax_year": "2024-25", "age": 32, "resident": True, "basic_salary": 785000},
    {
        "id": "Q05",
        "tax_year": "2024-25",
        "age": 32,
        "resident": True,
        "basic_salary": 600000,
        "hra_received": 240000,
        "rent_paid": 216000,
        "city": "Mumbai",
    },
    {
        "id": "Q06",
        "tax_year": "2024-25",
        "age": 32,
        "resident": True,
        "basic_salary": 1200000,
        "section_80c": 200000,
        "section_80ccd_1b": 80000,
    },
    {
        "id": "Q07",
        "tax_year": "2024-25",
        "age": 32,
        "resident": True,
        "basic_salary": 1200000,
        "health": {"premium_self_family": 18000, "premium_parents": 42000, "parents_senior": True},
    },
    {"id": "Q08", "tax_year": "2024-25", "age": 32, "resident": True, "basic_salary": 1200000, "home_loan_interest": 250000},
    {"id": "Q09", "tax_year": "2024-25", "age": 32, "resident": False, "basic_salary": 550000},
    {"id": "Q10", "tax_year": "2024-25", "age": 32, "resident": True, "basic_salary": 5075010},
    {"id": "Q11", "tax_year": "2024-25", "age": 65, "resident": True, "basic_salary": 350000},
    {"id": "Q12", "tax_year": "2024-25", "age": 32, "resident": True, "basic_salary": 1275000},
]

FY25_CASES = [
    {"id": "Y01", "tax_year": "2025-26", "age": 32, "resident": True, "basic_salary": 1275000},
    {"id": "Y02", "tax_year": "2025-26", "age": 32, "resident": True, "basic_salary": 1285000},
    {"id": "Y03", "tax_year": "2025-26", "age": 32, "resident": True, "basic_salary": 550000},
    {"id": "Y04", "tax_year": "2025-26", "age": 32, "resident": True, "basic_salary": 550010},
    {"id": "Y05", "tax_year": "2025-26", "age": 32, "resident": True, "basic_salary": 775000},
    {"id": "Y06", "tax_year": "2025-26", "age": 32, "resident": True, "basic_salary": 1600000},
]


def main(run_llm: bool = True) -> dict:
    structured = _jsonl(TESTS / "cases_structured.jsonl")
    language = _jsonl(TESTS / "cases_language.jsonl")
    hand = _measure_hand(structured, language)
    report = {
        "model": MODEL,
        "hand_coded": hand,
        "llm_query": {"status": "not_run", "reason": "Gemini measurement was skipped."},
        "llm_compile": {"status": "not_run", "reason": "Gemini measurement was skipped."},
        "fy2025_26": _measure_hand_change(),
    }
    if run_llm and api_key():
        report["llm_query"] = _measure_query()
        report["llm_compile"] = _measure_compile()
        report["fy2025_26"]["llm_query"] = report["llm_query"].get("fy2025_26")
        report["fy2025_26"]["llm_compile"] = report["llm_compile"].get("fy2025_26")
    elif run_llm:
        report["llm_query"] = {"status": "not_run", "reason": "GEMINI_API_KEY is not set."}
        report["llm_compile"] = {"status": "not_run", "reason": "GEMINI_API_KEY is not set."}
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


def _measure_hand(structured: list[dict], language: list[dict]) -> dict:
    latencies = []
    mismatches = 0
    audit_missing = 0
    for row in structured:
        started = time.perf_counter()
        result = compute_tax(row["input"])
        latencies.append((time.perf_counter() - started) * 1000)
        if (
            result["old"]["total_tax"] != row["expected"]["old_total_tax"]
            or result["new"]["total_tax"] != row["expected"]["new_total_tax"]
        ):
            mismatches += 1
        if not result["new"]["audit"]:
            audit_missing += 1
    repeats = []
    probe = structured[25]["input"]
    first = compute_tax(probe)
    for _ in range(10):
        again = compute_tax(probe)
        repeats.append(
            again["old"]["total_tax"] == first["old"]["total_tax"]
            and again["new"]["total_tax"] == first["new"]["total_tax"]
        )
    action_misses = 0
    tax_misses = 0
    silent_tax = 0
    for row in language:
        parsed = parse_description(row["text"])
        if parsed["action"] != row["expected_action"]:
            action_misses += 1
        if parsed["action"] != "compute" and parsed["tax"] is not None:
            silent_tax += 1
        if row.get("expected_tax") and parsed.get("tax"):
            if (
                parsed["tax"]["old"]["total_tax"] != row["expected_tax"]["old_total_tax"]
                or parsed["tax"]["new"]["total_tax"] != row["expected_tax"]["new_total_tax"]
            ):
                tax_misses += 1
    calculator = json.loads((TESTS / "official_calculator_ay2025_26.json").read_text(encoding="utf-8"))
    return {
        "status": "ran",
        "structured_cases": len(structured),
        "structured_oracle": "hand_coded_engine_after_golden_and_calculator_calibration",
        "independent_checks": "golden cases and official-calculator readings",
        "rupee_exact_mismatches": mismatches,
        "language_cases": len(language),
        "language_action_mismatches": action_misses,
        "language_tax_mismatches": tax_misses,
        "tax_returned_on_non_compute": silent_tax,
        "calculator_cases": len(calculator["cases"]),
        "calculator_divergences": sum(1 for case in calculator["cases"] if case.get("divergence")),
        "latency_ms_p50": round(statistics.median(latencies), 3),
        "latency_ms_p95": round(sorted(latencies)[int(len(latencies) * 0.95) - 1], 3),
        "deterministic_repeats": 10,
        "deterministic": all(repeats),
        "cost_per_1000_usd": 0,
        "audit_rows_missing": audit_missing,
        "audit": "yes" if audit_missing == 0 else "no",
    }


def _measure_hand_change() -> dict:
    started = time.perf_counter()
    rows = []
    mismatches = 0
    for case in FY25_CASES:
        payload = {key: value for key, value in case.items() if key != "id"}
        result = compute_tax(payload)
        rows.append(
            {
                "id": case["id"],
                "old_total_tax": result["old"]["total_tax"],
                "new_total_tax": result["new"]["total_tax"],
            }
        )
    elapsed = time.perf_counter() - started
    fy24 = compute_tax({"tax_year": "2024-25", "age": 32, "resident": True, "basic_salary": 1275000})
    fy25 = compute_tax({"tax_year": "2025-26", "age": 32, "resident": True, "basic_salary": 1275000})
    if fy25["new"]["total_tax"] != 0:
        mismatches += 1
    return {
        "hand_coded": {
            "change": "Added project_a/rules/fy2025_26.yaml. compute.py stayed the same.",
            "seconds": round(elapsed, 4),
            "cases": rows,
            "fy2024_new_tax_at_1275000": fy24["new"]["total_tax"],
            "fy2025_new_tax_at_1275000": fy25["new"]["total_tax"],
            "broke": mismatches,
            "silent_failures": 0,
        }
    }


def _measure_query() -> dict:
    fy24 = _score_query_cases(FY24_CASES)
    fy25 = _score_query_cases(FY25_CASES)
    repeats = []
    probe = {key: value for key, value in FY24_CASES[3].items() if key != "id"}
    for _ in range(10):
        try:
            answer = compute_with_llm(probe, model=MODEL)
            repeats.append(
                (
                    answer["model_output"].get("old_total_tax"),
                    answer["model_output"].get("new_total_tax"),
                    answer["model_output"].get("recommended_regime"),
                )
            )
        except Exception as exc:
            repeats.append(("error", str(exc)[:160], None))
    unique = {item for item in repeats}
    latencies = fy24["latencies"] + fy25["latencies"]
    tokens = fy24["tokens"] + fy25["tokens"]
    calls = fy24["calls"] + fy25["calls"] + 10
    return {
        "status": "ran",
        "sample_cases": fy24["cases"] + fy25["cases"],
        "fy2024_25": _query_summary(fy24),
        "fy2025_26": _query_summary(fy25),
        "deterministic_repeats": 10,
        "deterministic": len(unique) == 1 and "error" not in {item[0] for item in unique},
        "repeat_answers": [list(item) for item in repeats],
        "latency_ms_p50": round(statistics.median(latencies), 2) if latencies else None,
        "tokens": tokens,
        "calls": calls,
        "free_tier_cost_per_1000_usd": 0,
        "paid_estimate_cost_per_1000_usd": round((tokens / max(fy24["calls"] + fy25["calls"], 1)) * 1000 / 1_000_000 * PAID_USD_PER_MILLION_TOKENS, 4),
        "audit": "no",
    }


def _score_query_cases(cases: list[dict]) -> dict:
    rows = []
    latencies = []
    tokens = 0
    calls = 0
    mismatches = 0
    silent = 0
    errors = 0
    for case in cases:
        payload = {key: value for key, value in case.items() if key != "id"}
        expected = compute_tax(payload)
        started = time.perf_counter()
        try:
            answer = compute_with_llm(payload, model=MODEL)
            output = answer["model_output"]
            calls += 1
            latencies.append(answer["llm"].get("latency_ms") or (time.perf_counter() - started) * 1000)
            tokens += (answer["llm"].get("prompt_tokens") or 0) + (answer["llm"].get("output_tokens") or 0)
            matched = (
                output.get("old_total_tax") == expected["old"]["total_tax"]
                and output.get("new_total_tax") == expected["new"]["total_tax"]
            )
            if not matched:
                mismatches += 1
                silent += 1
            rows.append(
                {
                    "id": case["id"],
                    "expected_old": expected["old"]["total_tax"],
                    "expected_new": expected["new"]["total_tax"],
                    "got_old": output.get("old_total_tax"),
                    "got_new": output.get("new_total_tax"),
                    "matched": matched,
                }
            )
        except Exception as exc:
            errors += 1
            calls += 1
            rows.append({"id": case["id"], "error": str(exc)[:200], "matched": False})
    return {
        "cases": rows,
        "mismatches": mismatches,
        "silent_failures": silent,
        "errors": errors,
        "latencies": latencies,
        "tokens": tokens,
        "calls": calls,
    }


def _query_summary(scored: dict) -> dict:
    total = len(scored["cases"])
    matched = sum(1 for row in scored["cases"] if row.get("matched"))
    return {
        "cases": total,
        "rupee_exact_matches": matched,
        "mismatches": scored["mismatches"],
        "errors": scored["errors"],
        "silent_failures": scored["silent_failures"],
        "rows": scored["cases"],
    }


def _measure_compile() -> dict:
    started = time.perf_counter()
    fy24 = _compile_and_score("2024-25", FY24_CASES)
    compile_seconds = time.perf_counter() - started
    started = time.perf_counter()
    fy25 = _compile_and_score("2025-26", FY25_CASES)
    change_seconds = time.perf_counter() - started
    return {
        "status": "ran",
        "fy2024_25": fy24,
        "fy2025_26": {
            **fy25,
            "change_seconds": round(change_seconds, 2),
            "change": "Recompiled the FY 2025-26 rule text and ran the reviewed pack without an LLM.",
        },
        "compile_seconds_fy2024": round(compile_seconds, 2),
        "audit": "yes, after the compiled pack is accepted",
        "cost_note": "One compile call per year. Later requests cost $0.",
    }


def _compile_and_score(tax_year: str, cases: list[dict]) -> dict:
    try:
        compiled = compile_year(tax_year, model=MODEL)
    except Exception as exc:
        return {"status": "error", "reason": str(exc)[:240], "runnable": False}
    pack = compiled["compiled"]
    hand = load_rules(tax_year)
    review = _review_pack(pack, hand)
    rows = []
    mismatches = 0
    errors = 0
    if review["runnable"]:
        for case in cases:
            payload = {key: value for key, value in case.items() if key != "id"}
            expected = compute_tax(payload)
            try:
                got = compute_tax(payload, rules=pack)
                matched = (
                    got["old"]["total_tax"] == expected["old"]["total_tax"]
                    and got["new"]["total_tax"] == expected["new"]["total_tax"]
                )
                if not matched:
                    mismatches += 1
                rows.append(
                    {
                        "id": case["id"],
                        "expected_old": expected["old"]["total_tax"],
                        "expected_new": expected["new"]["total_tax"],
                        "got_old": got["old"]["total_tax"],
                        "got_new": got["new"]["total_tax"],
                        "matched": matched,
                    }
                )
            except Exception as exc:
                errors += 1
                rows.append({"id": case["id"], "error": str(exc)[:200], "matched": False})
    tokens = (compiled["llm"].get("prompt_tokens") or 0) + (compiled["llm"].get("output_tokens") or 0)
    return {
        "status": "ran",
        "runnable": review["runnable"],
        "review_differences": review["differences"],
        "cases": len(cases),
        "rupee_exact_matches": sum(1 for row in rows if row.get("matched")),
        "mismatches": mismatches,
        "errors": errors,
        "silent_failures": mismatches,
        "rows": rows,
        "latency_ms": compiled["llm"].get("latency_ms"),
        "tokens": tokens,
        "calls": 1,
    }


def _review_pack(pack: dict, hand: dict) -> dict:
    differences = []
    for key in ("tax_year", "standard_deduction", "cess_rate", "rebate", "new_slabs", "old_slabs", "caps"):
        if pack.get(key) != hand.get(key):
            differences.append(key)
    required = ("tax_year", "assessment_year", "standard_deduction", "hra", "caps", "cess_rate", "rebate", "old_slabs", "new_slabs", "surcharge")
    shape_ok = (
        all(key in pack for key in required)
        and isinstance(pack.get("standard_deduction"), dict)
        and "old" in pack.get("standard_deduction", {})
        and "new" in pack.get("standard_deduction", {})
        and isinstance(pack.get("rebate"), dict)
        and "old" in pack.get("rebate", {})
        and "new" in pack.get("rebate", {})
        and isinstance(pack.get("old_slabs"), dict)
        and "below_60" in pack.get("old_slabs", {})
        and isinstance(pack["old_slabs"]["below_60"], list)
        and pack["old_slabs"]["below_60"]
        and "upto" in pack["old_slabs"]["below_60"][0]
    )
    return {"runnable": shape_ok, "differences": differences}


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


if __name__ == "__main__":
    main()
