from __future__ import annotations

from project_b.reference import BOROUGHS, in_nyc, zip_matches_borough


def is_clean(row: dict) -> bool:
    if not row.get("unique_key") or row.get("created_dt") is None:
        return False
    if not row.get("agency") or not row.get("complaint_type") or not row.get("descriptor") or not row.get("status"):
        return False
    if (row.get("borough") or "").upper() not in BOROUGHS:
        return False
    if zip_matches_borough(row.get("incident_zip"), row.get("borough")) is not True:
        return False
    try:
        lat = float(row.get("latitude") or "")
        lon = float(row.get("longitude") or "")
    except ValueError:
        return False
    if not in_nyc(lat, lon):
        return False
    if row.get("closed_dt") is not None and row["closed_dt"] < row["created_dt"]:
        return False
    return True


def clean_rows(rows: list[dict]) -> list[dict]:
    return [row for row in rows if is_clean(row)]
