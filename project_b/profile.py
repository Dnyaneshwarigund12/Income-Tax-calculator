from __future__ import annotations

import re
from collections import Counter

from project_b.dates import date_format_name
from project_b.reference import in_nyc, looks_swapped, zip_matches_borough

PHONE = re.compile(r"\b(?:\+1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}\b")
EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
NAME = re.compile(r"\b(?:Mr|Mrs|Ms|Miss)\.?\s+[A-Z][a-z]+\s+[A-Z][a-z]+\b")


def profile(headers: list[str], rows: list[dict]) -> dict:
    nulls = Counter()
    keys = Counter()
    agencies = Counter()
    closed_before = []
    zip_mismatch = []
    outside = []
    swapped = []
    bad_coords = 0
    phone_hits = 0
    email_hits = 0
    name_hits = 0
    phone_examples = []
    email_examples = []
    missing_coord_examples = []
    null_by_agency = {}
    pairs = Counter()
    formats = Counter()
    date_formats = Counter()
    for row in rows:
        keys[row["unique_key"]] += 1
        agency = row["agency"] or "(blank)"
        agencies[agency] += 1
        null_by_agency.setdefault(agency, {"rows": 0, "missing_descriptor": 0, "missing_zip": 0})
        null_by_agency[agency]["rows"] += 1
        if not str(row.get("descriptor") or "").strip():
            null_by_agency[agency]["missing_descriptor"] += 1
        if not str(row.get("incident_zip") or "").strip():
            null_by_agency[agency]["missing_zip"] += 1
        for field in (
            "unique_key",
            "created_date",
            "closed_date",
            "agency",
            "complaint_type",
            "descriptor",
            "status",
            "resolution_description",
            "incident_zip",
            "borough",
            "latitude",
            "longitude",
        ):
            if not str(row.get(field) or "").strip():
                nulls[field] += 1
        formats[row.get("created_date") and "present" or "missing"] += 1
        date_formats[date_format_name(row.get("created_date")) or "missing"] += 1
        if row.get("closed_dt") and row.get("created_dt") and row["closed_dt"] < row["created_dt"]:
            closed_before.append(row["unique_key"])
        match = zip_matches_borough(row.get("incident_zip"), row.get("borough"))
        if match is False:
            zip_mismatch.append(row["unique_key"])
        try:
            lat = float(row.get("latitude") or "")
            lon = float(row.get("longitude") or "")
        except ValueError:
            bad_coords += 1
            if len(missing_coord_examples) < 5:
                missing_coord_examples.append(row["unique_key"])
            lat = lon = None
        if lat is not None:
            if looks_swapped(lat, lon):
                swapped.append(row["unique_key"])
            elif not in_nyc(lat, lon):
                outside.append(row["unique_key"])
        text = f"{row.get('descriptor','')} {row.get('resolution_description','')}"
        if PHONE.search(text):
            phone_hits += 1
            if len(phone_examples) < 5:
                phone_examples.append(row["unique_key"])
        if EMAIL.search(text):
            email_hits += 1
            if len(email_examples) < 5:
                email_examples.append(row["unique_key"])
        if NAME.search(text):
            name_hits += 1
        pairs[(row.get("complaint_type") or "", row.get("descriptor") or "")] += 1

    duplicate_keys = sorted(key for key, count in keys.items() if key and count > 1)
    return {
        "rows": len(rows),
        "columns": headers,
        "null_counts": dict(nulls),
        "agency_counts": dict(agencies),
        "duplicate_unique_keys": len(duplicate_keys),
        "duplicate_unique_key_examples": duplicate_keys[:5],
        "closed_before_created": len(closed_before),
        "closed_before_created_examples": closed_before[:5],
        "zip_borough_mismatch": len(zip_mismatch),
        "zip_borough_mismatch_examples": zip_mismatch[:5],
        "coordinates_unparsed_or_missing": bad_coords,
        "coordinates_unparsed_or_missing_examples": missing_coord_examples,
        "coordinates_outside_nyc": len(outside),
        "coordinates_look_swapped": len(swapped),
        "phone_pattern_rows": phone_hits,
        "phone_pattern_examples": phone_examples,
        "email_pattern_rows": email_hits,
        "email_pattern_examples": email_examples,
        "name_pattern_rows": name_hits,
        "null_by_agency": null_by_agency,
        "complaint_descriptor_pairs": len(pairs),
        "created_date_formats": dict(date_formats),
        "dataset_note": "The assignment asked for calendar year 2023. This run uses the user-supplied December 2026 extract.",
        "notes": [
            "Phone-pattern counts can include ticket-like numbers. They are a screening count, not confirmed personal data.",
            "ZIP 10463 is treated as valid for both Bronx and Manhattan.",
        ],
    }
