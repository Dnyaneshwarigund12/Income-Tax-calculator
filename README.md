# Fire AI — Project A and Project B

Salaried Indian income-tax engine. Tax numbers come from year-pack rules and a deterministic runner. Plain language is parsed into facts. Missing or contradictory facts become questions. An LLM is never the ship-path calculator.

## Run

One command reproduces the reported numbers:

```powershell
$env:PYTHONPATH = "D:\FireAI"
python reproduce.py
```

That command runs the tests, measures Project A, measures Project B with the sampled LLM review, and writes `RESULTS_A.md`, `RESULTS_B.md`, `DECISION_MATRIX.md`, and `AI_USAGE.md`.

Compute one structured case:

```powershell
python -m project_a.engine project_a/tests/sample_input.json
```

Parse one description:

```powershell
python -m project_a.parser "I am 32, resident, salary 12 lakh, no rent, no deductions."
```

Open the Salaried Income Tax Calculator:

```powershell
python -m project_a.web
```

Then visit http://127.0.0.1:8765

FY 2025-26 uses the same engine with a different year pack:

```powershell
python -c "from project_a.engine.compute import compute_tax; print(compute_tax({'tax_year':'2025-26','age':32,'resident':True,'basic_salary':1275000})['new']['total_tax'])"
```

## What is in place

- Official source notes: `project_a/sources/SOURCE_NOTES.md`
- FY 2024-25 and FY 2025-26 rule packs: `project_a/rules/`
- Engine with clause-level audit: `project_a/engine/`
- Plain-language parser: `project_a/parser/`
- Query-time LLM experiment: `project_a/llm_query/`
- LLM-compiled rules experiment: `project_a/llm_compile/`
- 489 structured cases, 50 language cases, 33 official-calculator checks

The official calculator and the Act differ on section 288B rounding, new-regime section 87A marginal relief, and surcharge marginal relief above Rs 50 lakh. The engine follows the Act.

Gemini experiments need `GEMINI_API_KEY` in `D:\FireAI\.env` or in the process environment. The default model is `gemini-flash-latest`. The file uses `GEMINI_API_KEY=...`, not PowerShell `$env:` syntax. Without that key the rule path still runs, and the LLM modules fail closed. `.env` is gitignored.

## Project B

The NYC 311 extract is `project_b/data/export.csv`, copied from the December 2026 download. That file is gitignored because of its size. Source checksum: `project_b/data/SOURCE.txt`.

```powershell
$env:PYTHONPATH = "D:\FireAI"
python -m project_b
python -m project_b --llm
python -m project_b.web
python -m pytest project_b/tests -q
```

The data-quality page is http://127.0.0.1:8766 after `python -m project_b.web`.

This writes `project_b/eval/metrics.json` and `RESULTS_B.md`.

## Results

- `RESULTS_A.md`
- `RESULTS_B.md`
- `DECISION_MATRIX.md`
- `AI_USAGE.md`

