import json
from pathlib import Path

from project_a.engine.compute import compute_tax

ROOT = Path(__file__).resolve().parent


def _load_jsonl(name: str) -> list[dict]:
    path = ROOT / name
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def test_structured_suite_has_at_least_200_cases():
    rows = _load_jsonl("cases_structured.jsonl")
    assert len(rows) >= 200


def test_structured_suite_matches_locked_expected_tax():
    for row in _load_jsonl("cases_structured.jsonl"):
        result = compute_tax(row["input"])
        assert result["old"]["total_tax"] == row["expected"]["old_total_tax"], row["id"]
        assert result["new"]["total_tax"] == row["expected"]["new_total_tax"], row["id"]
        assert result["recommended_regime"] == row["expected"]["recommended_regime"], row["id"]


def test_language_suite_has_50_cases_and_required_styles():
    rows = _load_jsonl("cases_language.jsonl")
    assert len(rows) == 50
    styles = {row["style"] for row in rows}
    assert {"clear_english", "hinglish", "incomplete", "contradictory", "out_of_scope"} <= styles
    actions = {row["expected_action"] for row in rows}
    assert actions == {"compute", "clarify", "refuse"}


def test_engine_is_deterministic_on_the_structured_suite():
    row = _load_jsonl("cases_structured.jsonl")[25]
    first = compute_tax(row["input"])
    for _ in range(9):
        again = compute_tax(row["input"])
        assert again["old"]["total_tax"] == first["old"]["total_tax"]
        assert again["new"]["total_tax"] == first["new"]["total_tax"]


def test_official_calculator_fixture_has_at_least_30_cases():
    payload = json.loads((ROOT / "official_calculator_ay2025_26.json").read_text(encoding="utf-8"))
    assert len(payload["cases"]) >= 30


def test_engine_matches_calculator_where_no_statutory_divergence_is_recorded():
    payload = json.loads((ROOT / "official_calculator_ay2025_26.json").read_text(encoding="utf-8"))
    age_for = {"below_60": 32, "senior_60_79": 65, "super_senior_80": 82}
    for case in payload["cases"]:
        if case.get("divergence"):
            continue
        age = age_for[case["age_band"]]
        for regime, standard in (("old", 50000), ("new", 75000)):
            result = compute_tax(
                {
                    "tax_year": "2024-25",
                    "age": age,
                    "resident": case["resident"],
                    "basic_salary": case["taxable_income"] + standard,
                }
            )
            assert result[regime]["total_income"] == case["taxable_income"], case["id"]
            assert result[regime]["total_tax"] == case[f"calculator_{regime}"], case["id"]
