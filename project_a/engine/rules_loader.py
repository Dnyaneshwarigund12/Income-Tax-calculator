"""Load a year pack. Tax numbers live in YAML; the procedure lives in Python."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

RULES_DIR = Path(__file__).resolve().parents[1] / "rules"


@lru_cache(maxsize=8)
def load_rules(tax_year: str) -> dict:
    path = RULES_DIR / f"fy{tax_year.replace('-', '_')}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"No rule pack for tax year {tax_year}: {path}")
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if data.get("tax_year") != tax_year:
        raise ValueError(f"Rule pack tax_year {data.get('tax_year')} does not match {tax_year}")
    return data
