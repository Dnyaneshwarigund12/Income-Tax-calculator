from __future__ import annotations

import argparse
import json
from pathlib import Path

from project_b.measure import DEFAULT_INPUT, run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Profile NYC 311 data and measure the Project B detectors.")
    parser.add_argument("--input", default=str(DEFAULT_INPUT), help="Path to the 311 CSV export.")
    parser.add_argument("--llm", action="store_true", help="Measure sampled Gemini review for every problem type.")
    args = parser.parse_args(argv)
    metrics = run(Path(args.input), llm=args.llm, keep_previous_llm=not args.llm)
    summary = {
        "rows": metrics["profile"]["rows"],
        "clean_rows": metrics["clean_rows"],
        "closed_before_created": metrics["profile"]["closed_before_created"],
        "zip_borough_mismatch": metrics["profile"]["zip_borough_mismatch"],
        "results": "RESULTS_B.md",
    }
    print(json.dumps(summary, indent=2))
    return 0
