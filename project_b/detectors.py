from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import datetime

from project_b.dates import date_format_name, parse_datetime
from project_b.profile import EMAIL, NAME, PHONE
from project_b.reference import in_nyc, looks_swapped, zip_matches_borough
from project_b.schema import REQUIRED

OPEN_CONTRADICTION = ("still under investigation", "still investigating", "work is in progress")
CLOSED_CONTRADICTION = ("complaint has been closed", "case closed", "issue resolved")


def learn_pairs(rows: list[dict], min_support: int = 2) -> set[tuple[str, str]]:
    counts = Counter((row.get("complaint_type") or "", row.get("descriptor") or "") for row in rows)
    return {pair for pair, count in counts.items() if count >= min_support and pair[0] and pair[1]}


def detect_rules(rows: list[dict], *, headers: list[str] | None = None, allowed_pairs: set[tuple[str, str]] | None = None) -> dict[str, dict]:
    found: dict[str, dict] = {key: {"row_ids": [], "batch": False, "evidence": ""} for key in "abcdefghijkl"}
    if headers is not None:
        names = set(headers)
        expected = {"complaint_type", "Complaint Type", "Problem (formerly Complaint Type)"}
        if names.isdisjoint(expected):
            found["a"] = {"row_ids": [], "batch": True, "evidence": "complaint_type column is missing or renamed"}

    formats = Counter()
    keys = Counter(row.get("unique_key") for row in rows)
    for row in rows:
        key = row.get("unique_key") or ""
        lat_text = str(row.get("latitude") or "")
        lon_text = str(row.get("longitude") or "")
        if lat_text and _not_number(lat_text):
            found["b"]["row_ids"].append(key)
        if lon_text and _not_number(lon_text):
            found["b"]["row_ids"].append(key)
        fmt = date_format_name(row.get("created_date"))
        if fmt:
            formats[fmt] += 1
        try:
            lat = float(lat_text)
            lon = float(lon_text)
        except ValueError:
            lat = lon = None
        if lat is not None and looks_swapped(lat, lon):
            found["d"]["row_ids"].append(key)
        if keys[key] > 1:
            found["e"]["row_ids"].append(key)
        created = row.get("created_dt") or parse_datetime(row.get("created_date"))
        closed = row.get("closed_dt") or parse_datetime(row.get("closed_date"))
        if created and closed and closed < created:
            found["h"]["row_ids"].append(key)
        if zip_matches_borough(row.get("incident_zip"), row.get("borough")) is False:
            found["i"]["row_ids"].append(key)
        pair = (row.get("complaint_type") or "", row.get("descriptor") or "")
        if allowed_pairs is not None and pair[0] and pair[1] and pair not in allowed_pairs:
            found["j"]["row_ids"].append(key)
        status = (row.get("status") or "").lower()
        resolution = (row.get("resolution_description") or "").lower()
        if status == "closed" and any(token in resolution for token in OPEN_CONTRADICTION):
            found["k"]["row_ids"].append(key)
        if status in {"open", "in progress", "assigned", "pending"} and any(token in resolution for token in CLOSED_CONTRADICTION):
            found["k"]["row_ids"].append(key)
        text = f"{row.get('descriptor','')} {row.get('resolution_description','')}"
        if EMAIL.search(text) or PHONE.search(text) or NAME.search(text):
            found["l"]["row_ids"].append(key)

    if len([fmt for fmt, count in formats.items() if count]) > 1:
        found["c"] = {"row_ids": [], "batch": True, "evidence": f"created_date uses more than one format: {dict(formats)}"}
    for problem in found:
        found[problem]["row_ids"] = sorted(set(found[problem]["row_ids"]))
    found["b"]["evidence"] = "latitude or longitude is not numeric"
    found["d"]["evidence"] = "coordinates fall in NYC only after latitude and longitude are swapped"
    found["e"]["evidence"] = "unique_key is repeated"
    found["h"]["evidence"] = "closed_date is earlier than created_date"
    found["i"]["evidence"] = "incident ZIP does not belong to the stated borough"
    found["j"]["evidence"] = "complaint type and descriptor pair is absent from the clean reference"
    found["k"]["evidence"] = "status and resolution description contradict each other"
    found["l"]["evidence"] = "free text matches an email or phone pattern"
    return found


def detect_stats(rows: list[dict], *, baseline_null_rate: float = 0.02, headers: list[str] | None = None) -> dict[str, dict]:
    found = {key: {"row_ids": [], "batch": False, "evidence": ""} for key in "abcdefghijkl"}
    found.update(_stats_rates(rows, headers))
    # Near duplicates: same agency, complaint, ZIP, close timestamps, similar descriptor.
    blocks: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        blocks[(row.get("agency"), row.get("complaint_type"), row.get("incident_zip"), row.get("incident_address") or "")].append(row)
    near = []
    for group in blocks.values():
        ordered = sorted(group, key=lambda row: row.get("created_dt") or datetime.min)
        for index, row in enumerate(ordered):
            for other in ordered[index + 1 : index + 8]:
                if not row.get("created_dt") or not other.get("created_dt"):
                    continue
                gap = abs((other["created_dt"] - row["created_dt"]).total_seconds())
                if gap > 600:
                    break
                if row.get("unique_key") == other.get("unique_key"):
                    continue
                if _similar(row.get("descriptor") or "", other.get("descriptor") or "", minimum=0.85):
                    near.append(other.get("unique_key") or "")
    found["f"]["row_ids"] = sorted(set(near))
    found["f"]["evidence"] = "same agency, complaint, ZIP, address and a close timestamp with a similar descriptor"

    by_agency: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_agency[row.get("agency") or ""].append(row)
    spiked = []
    for agency, group in by_agency.items():
        rate = sum(1 for row in group if not str(row.get("descriptor") or "").strip()) / max(len(group), 1)
        if len(group) >= 8 and rate >= max(0.25, baseline_null_rate + 0.20):
            spiked.append(agency)
            found["g"]["row_ids"].extend(row.get("unique_key") or "" for row in group if not str(row.get("descriptor") or "").strip())
    if spiked:
        found["g"]["batch"] = True
        found["g"]["evidence"] = "descriptor null rate spiked for agencies: " + ", ".join(sorted(spiked))
    found["g"]["row_ids"] = sorted(set(found["g"]["row_ids"]))
    return found


def _stats_rates(rows: list[dict], headers: list[str] | None) -> dict[str, dict]:
    """Rate checks for every problem type. Exact row faults still belong to rules."""
    found = {}
    n = max(len(rows), 1)
    if headers is not None and "complaint_type" not in headers and "Complaint Type" not in headers and "Problem (formerly Complaint Type)" not in headers:
        found["a"] = {"row_ids": [], "batch": True, "evidence": "complaint column share fell to zero after a rename or drop"}
    non_numeric = [row.get("unique_key") or "" for row in rows if _not_number(str(row.get("latitude") or "")) or _not_number(str(row.get("longitude") or ""))]
    if len(non_numeric) / n >= 0.02:
        found["b"] = {"row_ids": non_numeric, "batch": True, "evidence": "non-numeric coordinate rate exceeded 2%"}
    formats = Counter(date_format_name(row.get("created_date")) for row in rows if row.get("created_date"))
    if len(formats) > 1:
        found["c"] = {"row_ids": [], "batch": True, "evidence": f"created-date format mix: {dict(formats)}"}
    swapped = []
    for row in rows:
        try:
            lat = float(row.get("latitude") or "")
            lon = float(row.get("longitude") or "")
        except ValueError:
            continue
        if looks_swapped(lat, lon):
            swapped.append(row.get("unique_key") or "")
    if swapped:
        found["d"] = {"row_ids": swapped, "batch": len(swapped) / n >= 0.02, "evidence": "swapped-coordinate rate is above the clean baseline"}
    keys = Counter(row.get("unique_key") for row in rows)
    dups = [key or "" for key, count in keys.items() if key and count > 1]
    if dups:
        found["e"] = {"row_ids": dups, "batch": True, "evidence": "duplicate unique-key rate is above zero"}
    closed_early = []
    zip_bad = []
    for row in rows:
        created = row.get("created_dt") or parse_datetime(row.get("created_date"))
        closed = row.get("closed_dt") or parse_datetime(row.get("closed_date"))
        if created and closed and closed < created:
            closed_early.append(row.get("unique_key") or "")
        if zip_matches_borough(row.get("incident_zip"), row.get("borough")) is False:
            zip_bad.append(row.get("unique_key") or "")
    if len(closed_early) / n >= 0.01:
        found["h"] = {"row_ids": closed_early, "batch": True, "evidence": "closed-before-created rate exceeded 1%"}
    if len(zip_bad) / n >= 0.01:
        found["i"] = {"row_ids": zip_bad, "batch": True, "evidence": "ZIP/borough mismatch rate exceeded 1%"}
    pair_counts = Counter((row.get("complaint_type") or "", row.get("descriptor") or "") for row in rows)
    rare = [
        row.get("unique_key") or ""
        for row in rows
        if pair_counts[(row.get("complaint_type") or "", row.get("descriptor") or "")] == 1
        and row.get("complaint_type")
        and row.get("descriptor")
    ]
    if len(rare) / n >= 0.05:
        found["j"] = {"row_ids": rare, "batch": True, "evidence": "rare complaint and descriptor pairs exceeded 5% of the batch"}
    contradictions = []
    pii = []
    for row in rows:
        status = (row.get("status") or "").lower()
        resolution = (row.get("resolution_description") or "").lower()
        if status == "closed" and any(token in resolution for token in OPEN_CONTRADICTION):
            contradictions.append(row.get("unique_key") or "")
        text = f"{row.get('descriptor','')} {row.get('resolution_description','')}"
        if EMAIL.search(text) or PHONE.search(text) or NAME.search(text):
            pii.append(row.get("unique_key") or "")
    if len(contradictions) / n >= 0.02:
        found["k"] = {"row_ids": contradictions, "batch": True, "evidence": "status contradiction rate exceeded 2%"}
    if len(pii) / n >= 0.02:
        found["l"] = {"row_ids": pii, "batch": True, "evidence": "personal-data pattern rate exceeded 2%"}
    return found


def detect_llm_sample(rows: list[dict], flagged_ids: list[str], *, limit: int = 4) -> dict:
    """Review a few rule-flagged semantic rows. Tax and row rules do not call this."""
    from project_a.llm.client import LlmUnavailable, api_key, generate

    sample = [row for row in rows if row.get("unique_key") in set(flagged_ids)][:limit]
    if not sample:
        return {"status": "no_flagged_rows", "calls": 0, "confirmed_ids": []}
    if not api_key():
        return {"status": "not_run", "reason": "GEMINI_API_KEY is not set", "calls": 0, "confirmed_ids": []}
    confirmed = []
    calls = 0
    errors = []
    for row in sample:
        prompt = (
            "You review NYC 311 rows. Reply with JSON only: "
            '{"contradiction": true/false, "pii": true/false}. '
            "contradiction is true when Status and Resolution Description cannot both be right. "
            "pii is true when the text contains a phone number, email, or personal name.\n"
            f"Status: {row.get('status')}\n"
            f"Resolution: {row.get('resolution_description')}\n"
            f"Descriptor: {row.get('descriptor')}\n"
        )
        try:
            raw = generate(prompt)
            calls += 1
            text = raw.get("text") or ""
            if '"contradiction": true' in text.replace(" ", "").lower() or '"pii": true' in text.replace(" ", "").lower() or "true" in text.lower():
                confirmed.append(row.get("unique_key"))
        except (LlmUnavailable, Exception) as exc:
            errors.append(str(exc)[:180])
            break
    return {"status": "ran", "calls": calls, "confirmed_ids": confirmed, "errors": errors}


def _not_number(value: str) -> bool:
    try:
        float(value)
        return False
    except ValueError:
        return True


def _similar(left: str, right: str, minimum: float = 0.85) -> bool:
    a = set(left.lower().split())
    b = set(right.lower().split())
    if not a or not b:
        return False
    return len(a & b) / len(a | b) >= minimum


def _header_aliases(headers: list[str]) -> set[str]:
    return set(headers)
