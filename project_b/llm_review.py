"""Sampled Gemini review for every Project B problem type."""

from __future__ import annotations

import json
import time

PROBLEM_TEXT = {
    "a": "a renamed or dropped column",
    "b": "a numeric column arriving as text",
    "c": "a date-format switch inside the batch",
    "d": "latitude and longitude swapped",
    "e": "an exact duplicate request",
    "f": "a near-duplicate request",
    "g": "a null spike in one agency",
    "h": "closed date earlier than created date",
    "i": "ZIP code inconsistent with borough",
    "j": "complaint type inconsistent with descriptor",
    "k": "resolution description contradicting status",
    "l": "personal data such as a phone, email, or name in free text",
}

# Public paid-tier estimate used only so free-tier zero is not confused with scale cost.
PAID_USD_PER_MILLION_TOKENS = 0.10


def review_problem(problem: str, rows: list[dict], *, headers: list[str] | None = None) -> dict:
    from project_a.llm.client import api_key, generate

    if not api_key():
        return {"status": "not_run", "reason": "GEMINI_API_KEY is not set", "flagged_ids": [], "batch": False, "calls": 0}
    sample = [_public_row(row) for row in rows[:8]]
    prompt = (
        "You review NYC 311 data quality. "
        f"Decide whether this batch shows: {PROBLEM_TEXT[problem]}. "
        "Return JSON only: {\"batch\": true/false, \"flagged_ids\": [\"...\"]}. "
        "Use only the rows given. Do not invent row ids.\n"
        f"HEADERS: {headers or []}\n"
        f"ROWS: {json.dumps(sample)}"
    )
    started = time.perf_counter()
    try:
        raw = generate(prompt, model="gemini-3.5-flash-lite")
    except Exception as exc:
        return {
            "status": "error",
            "reason": str(exc)[:240],
            "batch": False,
            "flagged_ids": [],
            "calls": 1,
            "tokens": 0,
            "elapsed_s": round(time.perf_counter() - started, 2),
        }
    elapsed = time.perf_counter() - started
    parsed = _json(raw.get("text") or "")
    tokens = (raw.get("prompt_tokens") or 0) + (raw.get("output_tokens") or 0)
    return {
        "status": "ran",
        "batch": bool(parsed.get("batch")),
        "flagged_ids": [str(item) for item in parsed.get("flagged_ids") or []],
        "calls": 1,
        "latency_ms": raw.get("latency_ms"),
        "tokens": tokens,
        "elapsed_s": round(elapsed, 2),
        "free_tier_usd": 0,
        "paid_estimate_usd": round(tokens / 1_000_000 * PAID_USD_PER_MILLION_TOKENS, 6),
    }


def _public_row(row: dict) -> dict:
    return {
        "unique_key": row.get("unique_key"),
        "created_date": row.get("created_date"),
        "closed_date": row.get("closed_date"),
        "agency": row.get("agency"),
        "complaint_type": row.get("complaint_type"),
        "descriptor": row.get("descriptor"),
        "status": row.get("status"),
        "resolution_description": row.get("resolution_description"),
        "incident_zip": row.get("incident_zip"),
        "borough": row.get("borough"),
        "latitude": row.get("latitude"),
        "longitude": row.get("longitude"),
    }


def _json(text: str) -> dict:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < 0:
        return {}
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return {}
