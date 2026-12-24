"""Canonical 311 fields. The December 2026 export uses the renamed complaint columns."""

from __future__ import annotations

ALIASES = {
    "unique_key": ("Unique Key", "unique_key"),
    "created_date": ("Created Date", "created_date"),
    "closed_date": ("Closed Date", "closed_date"),
    "agency": ("Agency", "agency"),
    "complaint_type": ("Problem (formerly Complaint Type)", "Complaint Type", "complaint_type"),
    "descriptor": ("Problem Detail (formerly Descriptor)", "Descriptor", "descriptor"),
    "status": ("Status", "status"),
    "resolution_description": ("Resolution Description", "resolution_description"),
    "incident_zip": ("Incident Zip", "incident_zip"),
    "incident_address": ("Incident Address", "incident_address"),
    "borough": ("Borough", "borough"),
    "latitude": ("Latitude", "latitude"),
    "longitude": ("Longitude", "longitude"),
}

REQUIRED = tuple(ALIASES)


def resolve_header(headers: list[str], field: str) -> str | None:
    present = set(headers)
    for alias in ALIASES[field]:
        if alias in present:
            return alias
    return None
