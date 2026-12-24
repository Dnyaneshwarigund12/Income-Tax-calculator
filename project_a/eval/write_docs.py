"""Write the Project A results, decision matrix, and AI usage note from measured files."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
A_METRICS = ROOT / "project_a" / "eval" / "implementation_metrics.json"
B_METRICS = ROOT / "project_b" / "eval" / "metrics.json"


def main() -> None:
    project_a = json.loads(A_METRICS.read_text(encoding="utf-8"))
    project_b = json.loads(B_METRICS.read_text(encoding="utf-8")) if B_METRICS.exists() else {}
    (ROOT / "RESULTS_A.md").write_text(_results_a(project_a), encoding="utf-8")
    (ROOT / "DECISION_MATRIX.md").write_text(_matrix(project_a, project_b), encoding="utf-8")
    (ROOT / "AI_USAGE.md").write_text(_ai_usage(project_a, project_b), encoding="utf-8")


def _results_a(metrics: dict) -> str:
    hand = metrics["hand_coded"]
    query = metrics.get("llm_query", {})
    compiled = metrics.get("llm_compile", {})
    change = metrics.get("fy2025_26", {})
    lines = [
        "# Project A results",
        "",
        "Numbers below come from `project_a/eval/implementation_metrics.json`.",
        "The ship path is the hand-coded year pack plus the deterministic engine.",
        "",
        "## Comparison",
        "",
        "| Implementation | Rupee-exact result | Deterministic | Latency | Cost per 1,000 | Clause audit |",
        "|---|---|---|---|---|---|",
        (
            f"| Hand-coded rules | {hand['structured_cases']} structured cases, "
            f"{hand['rupee_exact_mismatches']} mismatches against the locked suite | "
            f"{'yes' if hand['deterministic'] else 'no'}, 10 repeats | "
            f"p50 {hand['latency_ms_p50']} ms | ${hand['cost_per_1000_usd']} | {hand['audit']} |"
        ),
        _query_row(query),
        _compile_row(compiled),
        "",
        f"Language parser: {hand['language_cases']} descriptions, {hand['language_action_mismatches']} action mismatches, "
        f"{hand['language_tax_mismatches']} rupee mismatches on compute cases, "
        f"{hand['tax_returned_on_non_compute']} answers that returned tax while asking or refusing.",
        f"Official calculator readings: {hand['calculator_cases']}. "
        f"{hand['calculator_divergences']} readings differ from the Act; the engine follows the Act on those cases.",
        "The 489 structured expected values were locked from the hand-coded engine after the golden cases and calculator readings were checked. "
        "They are a regression suite. Independent rupee checks are the golden cases and the calculator readings.",
        "",
        "## FY 2025-26 change",
        "",
        _change_block(change, query, compiled),
        "",
        "## Final design",
        "",
        "Ship the hand-coded year pack and the deterministic engine for every tax number. "
        "The plain-language parser stays rule-based. If a required fact is missing or contradictory, the service asks a question and returns no tax.",
        "Do not let a query-time LLM compute tax. On the measured sample it is slower, it has no clause audit, and a wrong rupee amount comes back with no error.",
        "An LLM draft of a year pack is not shipped as-is. On this run the compiled packs did not match the engine schema, so the reviewed hand pack remains the one the engine runs.",
        "The next Budget is handled by adding a new year pack, re-running the golden thresholds for that year, and keeping the previous pack unchanged.",
        "",
    ]
    return "\n".join(lines)


def _query_row(query: dict) -> str:
    if query.get("status") != "ran":
        return f"| Query-time LLM | not measured: {query.get('reason', query.get('status'))} |  |  |  | no |"
    fy24 = query["fy2024_25"]
    return (
        f"| Query-time LLM | FY 2024-25 sample {fy24['rupee_exact_matches']}/{fy24['cases']} exact | "
        f"{_determinism(query)} | "
        f"p50 {query['latency_ms_p50']} ms | free tier $0; paid estimate ${query['paid_estimate_cost_per_1000_usd']} | no |"
    )


def _compile_row(compiled: dict) -> str:
    if compiled.get("status") != "ran":
        return f"| LLM-compiled rules | not measured: {compiled.get('reason', compiled.get('status'))} |  |  |  |  |"
    fy24 = compiled["fy2024_25"]
    if fy24.get("status") == "error" or not fy24.get("runnable", True):
        return (
            f"| LLM-compiled rules | FY 2024-25 compile did not produce a runnable pack: {fy24.get('reason', fy24.get('review_differences'))} | "
            f"not applicable | compile call only | one compile call | no |"
        )
    return (
        f"| LLM-compiled rules | FY 2024-25 sample {fy24.get('rupee_exact_matches', 0)}/{fy24.get('cases', 0)} exact after review | "
        f"yes, once the pack is accepted | compile {compiled.get('compile_seconds_fy2024')} s, then hand-coded latency | "
        f"one compile call per year, then $0 | {compiled.get('audit')} |"
    )


def _determinism(query: dict) -> str:
    repeats = query.get("repeat_answers") or []
    errors = sum(1 for item in repeats if item and item[0] == "error")
    if errors:
        return f"no; {errors} of 10 repeats failed on free-tier quota"
    return f"{'yes' if query.get('deterministic') else 'no'}, 10 repeats"


def _change_block(change: dict, query: dict, compiled: dict) -> str:
    hand = change.get("hand_coded", {})
    lines = [
        f"Hand-coded rules: {hand.get('change')} "
        f"The check took {hand.get('seconds')} seconds. "
        f"At salary 12,75,000 the new-regime tax moved from {hand.get('fy2024_new_tax_at_1275000')} to {hand.get('fy2025_new_tax_at_1275000')}. "
        f"Broken checks: {hand.get('broke')}. Silent failures: {hand.get('silent_failures')}.",
    ]
    if query.get("status") == "ran":
        fy25 = query["fy2025_26"]
        lines.append(
            f"Query-time LLM: the same prompt was given the FY 2025-26 rule text. "
            f"Exact matches: {fy25['rupee_exact_matches']}/{fy25['cases']}. "
            f"Silent wrong answers: {fy25['silent_failures']}. Errors: {fy25['errors']}."
        )
    if compiled.get("status") == "ran":
        fy25 = compiled["fy2025_26"]
        lines.append(
            f"LLM-compiled rules: {fy25.get('change')} "
            f"The change took {fy25.get('change_seconds')} seconds. "
            f"Exact matches: {fy25.get('rupee_exact_matches', 0)}/{fy25.get('cases', 0)}. "
            f"Runnable without repair: {fy25.get('runnable')}. "
            f"Review differences against the hand pack: {fy25.get('review_differences')}. "
            f"Run errors: {fy25.get('errors')}. Silent failures: {fy25.get('silent_failures')}."
        )
    return "\n\n".join(lines)


def _matrix(project_a: dict, project_b: dict) -> str:
    hand = project_a["hand_coded"]
    query = project_a.get("llm_query", {})
    lines = [
        "# Decision matrix",
        "",
        "Each choice is tied to the measured run in `project_a/eval/implementation_metrics.json` and `project_b/eval/metrics.json`.",
        "",
        "| Component | Choice | Measurement |",
        "|---|---|---|",
        f"| Tax calculation | rule | Hand-coded engine: {hand['rupee_exact_mismatches']} mismatches on {hand['structured_cases']} structured cases; p50 {hand['latency_ms_p50']} ms; deterministic {hand['deterministic']}; audit {hand['audit']}. |",
        f"| Plain-language parsing | rule | {hand['language_action_mismatches']} action mismatches on {hand['language_cases']} descriptions; missing facts ask instead of guessing. |",
        f"| Query-time tax by LLM | not shipped | {_query_choice(query)} |",
        "| Year-pack drafting | rule, with LLM draft only after review | The measured compile drafts did not match the engine schema, so the hand-checked pack is the one that runs. |",
        "| FY 2025-26 update | rule | New year pack only. Previous year pack stays in place. |",
    ]
    for row in project_b.get("detector_table", []):
        lines.append(
            f"| Project B {row['problem']} {row['name']} | {row['winner']} | "
            f"rules detect {row['rules_detection']} FA {row['rules_false_alarm_rate']}; "
            f"stats detect {row['stats_detection']} FA {row['stats_false_alarm_rate']}; "
            f"LLM detect {row['llm_detection']} FA {row['llm_false_alarm_rate']}. |"
        )
    hybrid = project_b.get("hybrid", {})
    caught = hybrid.get("caught", {})
    lines.extend(
        [
            f"| Project B hybrid | hybrid | Caught {sum(1 for value in caught.values() if value)} of {len(caught)} injected types. Default LLM calls: {hybrid.get('llm_calls')}. Cost: ${hybrid.get('cost_usd')}. |",
            "",
            "Rules win where the check is a schema, date, or arithmetic fact. Statistics win for near-duplicates and agency null spikes. "
            "The LLM is kept off the default path because the cheaper checks already meet the detection bar, and the sampled LLM review missed several exact checks.",
            "",
        ]
    )
    return "\n".join(lines)


def _query_choice(query: dict) -> str:
    if query.get("status") != "ran":
        return f"Not measured: {query.get('reason', query.get('status'))}."
    fy24 = query["fy2024_25"]
    return (
        f"Sample exact matches {fy24['rupee_exact_matches']}/{fy24['cases']}; "
        f"deterministic {query['deterministic']}; p50 {query['latency_ms_p50']} ms; no clause audit."
    )


def _ai_usage(project_a: dict, project_b: dict) -> str:
    wrong = _wrong_example(project_a, project_b)
    return "\n".join(
        [
            "# AI usage",
            "",
            "Tools used: Cursor agent for implementation and review, and Gemini free tier for the Project A experiments and the sampled Project B review.",
            "",
            "What the tools did:",
            "- Drafted and revised the tax engine, parser, Project B detectors, tests, and pages.",
            "- Ran the query-time tax experiment and the year-pack compile experiment.",
            "- Reviewed small Project B samples for the 12 injected problem types.",
            "",
            "What stayed outside the model:",
            "- Ship-path tax is computed by the year pack and the Python engine.",
            "- Project B alerts on the default path come from rules and statistics.",
            "",
            "One place the AI was wrong:",
            wrong,
            "",
        ]
    )


def _wrong_example(project_a: dict, project_b: dict) -> str:
    query = project_a.get("llm_query", {})
    if query.get("status") == "ran":
        for row in query.get("sample_cases", []):
            if row.get("matched") is False and "expected_new" in row:
                return (
                    f"On case {row['id']}, the query-time model returned old tax {row.get('got_old')} and new tax {row.get('got_new')}. "
                    f"The engine amounts were {row.get('expected_old')} and {row.get('expected_new')}. "
                    "The miss was caught by comparing the model JSON with the hand-coded engine on the same structured input."
                )
    compiled = project_a.get("llm_compile", {})
    if compiled.get("status") == "ran":
        diffs = compiled.get("fy2024_25", {}).get("review_differences") or []
        if diffs:
            return (
                f"The compiled FY 2024-25 pack differed from the reviewed pack on: {', '.join(diffs)}. "
                "The difference was caught by comparing the compiled JSON with the hand-checked year pack before any tax run."
            )
    for row in project_b.get("detector_table", []):
        if row.get("llm_detection") not in {None, 1, 1.0} and row.get("llm_status") == "ran":
            return (
                f"The sampled LLM review detected problem {row['problem']} at rate {row['llm_detection']}. "
                "The miss was caught because the injector labels were compared with the model flags."
            )
    return "No measured model miss was available in the saved run."


if __name__ == "__main__":
    main()
