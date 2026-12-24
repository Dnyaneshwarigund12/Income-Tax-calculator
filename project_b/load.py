from __future__ import annotations

import csv
from pathlib import Path

from project_b.dates import parse_datetime
from project_b.schema import ALIASES, REQUIRED, resolve_header


def read_raw(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(encoding="utf-8", errors="replace", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = list(reader.fieldnames or [])
        rows = [{key: (value or "") for key, value in row.items()} for row in reader]
    return headers, rows


def canonicalize(headers: list[str], raw_rows: list[dict[str, str]]) -> list[dict]:
    mapping = {field: resolve_header(headers, field) for field in REQUIRED}
    rows = []
    for index, raw in enumerate(raw_rows):
        item = {"_row": index, "_raw": raw}
        for field, header in mapping.items():
            item[field] = raw.get(header, "") if header else ""
        item["created_dt"] = parse_datetime(item["created_date"])
        item["closed_dt"] = parse_datetime(item["closed_date"])
        rows.append(item)
    return rows


def missing_fields(headers: list[str]) -> list[str]:
    return [field for field in REQUIRED if resolve_header(headers, field) is None]
