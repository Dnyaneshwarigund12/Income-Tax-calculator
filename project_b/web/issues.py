"""Find the service requests behind each quality problem."""

from __future__ import annotations

import json
import threading
from pathlib import Path

from project_b.load import canonicalize, read_raw
from project_b.profile import EMAIL, PHONE
from project_b.reference import borough_for_zip, zip_matches_borough

ROOT = Path(__file__).resolve().parents[1]
METRICS = ROOT / "eval" / "metrics.json"
DEFAULT_INPUT = ROOT / "data" / "export.csv"

KINDS = {
    "closed_before_created": "Closed before it was created",
    "zip_borough_mismatch": "ZIP does not match the borough",
    "missing_location": "Location is missing",
    "phone_pattern": "Possible phone number in the text",
    "email_pattern": "Email address in the text",
}

_lock = threading.Lock()
_rows: list[dict] | None = None
_source: Path | None = None


def data_path() -> Path:
    if METRICS.exists():
        payload = json.loads(METRICS.read_text(encoding="utf-8"))
        recorded = Path(str(payload.get("input") or ""))
        if recorded.exists():
            return recorded
    return DEFAULT_INPUT


def load_rows() -> list[dict]:
    global _rows, _source
    path = data_path()
    with _lock:
        if _rows is not None and _source == path:
            return _rows
        headers, raw_rows = read_raw(path)
        _rows = canonicalize(headers, raw_rows)
        _source = path
        return _rows


def matching_rows(kind: str, query: str = "", agency: str = "") -> list[dict]:
    if kind not in KINDS:
        raise KeyError(kind)
    needle = query.strip().lower()
    agency = agency.strip().upper()
    found = []
    for row in load_rows():
        if not _matches(kind, row):
            continue
        row_agency = (row.get("agency") or "").strip().upper() or "UNKNOWN"
        if agency and row_agency != agency:
            continue
        if needle and needle not in _search_text(row):
            continue
        found.append(row)
    return found


def issue_page(kind: str, query: str = "", agency: str = "", offset: int = 0, limit: int = 8) -> dict:
    rows = matching_rows(kind, query, agency)
    agencies = {}
    for row in matching_rows(kind, query):
        name = (row.get("agency") or "").strip() or "Unknown"
        agencies[name] = agencies.get(name, 0) + 1
    offset = max(0, offset)
    limit = min(25, max(1, limit))
    page = rows[offset : offset + limit]
    return {
        "kind": kind,
        "title": KINDS[kind],
        "total": len(rows),
        "offset": offset,
        "limit": limit,
        "agencies": [{"name": name, "count": count} for name, count in sorted(agencies.items(), key=lambda item: (-item[1], item[0]))],
        "items": [_summary(kind, row) for row in page],
    }


def request_detail(unique_key: str) -> dict | None:
    key = unique_key.strip()
    for row in load_rows():
        if row.get("unique_key") == key:
            problems = [kind for kind in KINDS if _matches(kind, row)]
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
                "incident_address": row.get("incident_address"),
                "borough": row.get("borough"),
                "latitude": row.get("latitude"),
                "longitude": row.get("longitude"),
                "problems": [{"kind": kind, "title": KINDS[kind], "why": _why(kind, row)} for kind in problems],
            }
    return None


def _matches(kind: str, row: dict) -> bool:
    if kind == "closed_before_created":
        return bool(row.get("closed_dt") and row.get("created_dt") and row["closed_dt"] < row["created_dt"])
    if kind == "zip_borough_mismatch":
        return zip_matches_borough(row.get("incident_zip"), row.get("borough")) is False
    if kind == "missing_location":
        try:
            float(row.get("latitude") or "")
            float(row.get("longitude") or "")
        except ValueError:
            return True
        return False
    text = _free_text(row)
    if kind == "phone_pattern":
        return PHONE.search(text) is not None
    if kind == "email_pattern":
        return EMAIL.search(text) is not None
    return False


def _free_text(row: dict) -> str:
    return f"{row.get('descriptor', '')} {row.get('resolution_description', '')}"


def _search_text(row: dict) -> str:
    parts = [
        row.get("unique_key"),
        row.get("agency"),
        row.get("complaint_type"),
        row.get("descriptor"),
        row.get("incident_address"),
        row.get("incident_zip"),
        row.get("borough"),
        row.get("status"),
        row.get("resolution_description"),
    ]
    return " ".join(str(part or "") for part in parts).lower()


def _summary(kind: str, row: dict) -> dict:
    return {
        "unique_key": row.get("unique_key"),
        "agency": row.get("agency") or "Unknown",
        "complaint_type": row.get("complaint_type") or "No complaint type",
        "created_date": row.get("created_date"),
        "borough": row.get("borough"),
        "incident_zip": row.get("incident_zip"),
        "why": _why(kind, row),
    }


def _why(kind: str, row: dict) -> str:
    if kind == "closed_before_created":
        return f"Closed on {row.get('closed_date')}, before it was created on {row.get('created_date')}."
    if kind == "zip_borough_mismatch":
        expected = borough_for_zip(row.get("incident_zip"))
        if expected in {None, "UNKNOWN"}:
            return f"ZIP {row.get('incident_zip')} is not a recognized NYC ZIP for {row.get('borough')}."
        place = "Bronx or Manhattan" if expected == "SPLIT" else expected.title()
        return f"ZIP {row.get('incident_zip')} belongs with {place}, but the borough is {row.get('borough')}."
    if kind == "missing_location":
        return "Latitude or longitude is missing."
    text = _free_text(row)
    match = PHONE.search(text) if kind == "phone_pattern" else EMAIL.search(text)
    if match is None:
        return KINDS[kind]
    start = max(0, match.start() - 36)
    end = min(len(text), match.end() + 36)
    snippet = " ".join(text[start:end].split())
    label = "Phone-like text" if kind == "phone_pattern" else "Email"
    return f"{label}: {snippet}"
