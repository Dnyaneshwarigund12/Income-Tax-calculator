import json
from pathlib import Path

from project_a.parser.pipeline import parse_description

ROOT = Path(__file__).resolve().parents[1] / "tests" / "cases_language.jsonl"


def main() -> None:
    rows = [json.loads(line) for line in ROOT.read_text(encoding="utf-8").splitlines() if line.strip()]
    mismatches = 0
    for row in rows:
        result = parse_description(row["text"])
        ok = result["action"] == row["expected_action"]
        if not ok:
            mismatches += 1
        tax = None
        if result.get("tax"):
            tax = (result["tax"]["old"]["total_tax"], result["tax"]["new"]["total_tax"])
        print(
            f"{row['id']} expected={row['expected_action']} got={result['action']} "
            f"field={result.get('missing_field')} tax={tax} :: {row['text'][:70]}"
        )
    print(f"mismatches {mismatches} / {len(rows)}")


if __name__ == "__main__":
    main()
