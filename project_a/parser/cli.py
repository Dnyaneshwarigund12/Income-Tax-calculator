"""Parse one plain-language description and print the rule decision."""

from __future__ import annotations

import argparse
import json
import sys

from project_a.parser.pipeline import parse_description


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Parse a salaried tax description. Tax is computed only by the rule engine.")
    parser.add_argument("text", nargs="?", help="Description text. Omit to read stdin.")
    parser.add_argument("--llm", action="store_true", help="Allow Gemini to fill only missing fields.")
    args = parser.parse_args(argv)
    text = args.text if args.text is not None else sys.stdin.read()
    result = parse_description(text, use_llm=args.llm)
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
