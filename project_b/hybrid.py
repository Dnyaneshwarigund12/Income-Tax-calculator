from __future__ import annotations

from project_b.detectors import detect_rules, detect_stats, learn_pairs

STATS_PROBLEMS = {"f", "g"}


def run_hybrid(rows: list[dict], reference_rows: list[dict], *, headers: list[str] | None = None) -> dict:
    allowed = learn_pairs(reference_rows)
    rules = detect_rules(rows, headers=headers, allowed_pairs=allowed)
    stats = detect_stats(rows, headers=headers)
    alerts = []
    for problem in "abcdefghijkl":
        payload = stats[problem] if problem in STATS_PROBLEMS else rules[problem]
        if payload.get("batch") or payload.get("row_ids"):
            alerts.append(
                {
                    "problem": problem,
                    "detector": "stats" if problem in STATS_PROBLEMS else "rules",
                    "batch": payload.get("batch", False),
                    "row_ids": payload.get("row_ids", [])[:20],
                    "row_count": len(payload.get("row_ids", [])),
                    "evidence": payload.get("evidence", ""),
                }
            )
    return {"alerts": alerts, "rules": rules, "stats": stats}
