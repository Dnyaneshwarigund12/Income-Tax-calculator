"""Command-line entry for the hand-coded engine."""

from __future__ import annotations

import argparse
import json
import sys

from project_a.engine.compute import compute_tax
from project_a.engine.schema import ValidationError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compute salaried income tax under both regimes.")
    parser.add_argument("input_json", help="Path to a structured taxpayer JSON file, or - for stdin")
    args = parser.parse_args(argv)
    raw_text = sys.stdin.read() if args.input_json == "-" else open(args.input_json, encoding="utf-8").read()
    try:
        result = compute_tax(json.loads(raw_text))
    except (ValidationError, json.JSONDecodeError, FileNotFoundError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2))
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
