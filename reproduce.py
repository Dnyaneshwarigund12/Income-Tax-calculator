"""Reproduce every reported Project A and Project B number."""

from __future__ import annotations

import subprocess
import sys


def main() -> int:
    commands = [
        [sys.executable, "-m", "pytest", "project_a/tests", "project_b/tests", "-q"],
        [sys.executable, "-m", "project_a.eval.measure_implementations"],
        [sys.executable, "-m", "project_b", "--llm"],
        [sys.executable, "-m", "project_a.eval.write_docs"],
    ]
    for command in commands:
        print(" ".join(command), flush=True)
        completed = subprocess.run(command, check=False)
        if completed.returncode != 0:
            return completed.returncode
    print("Wrote RESULTS_A.md, RESULTS_B.md, DECISION_MATRIX.md, and AI_USAGE.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
