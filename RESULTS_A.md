# Project A results

Numbers below come from `project_a/eval/implementation_metrics.json`.
The ship path is the hand-coded year pack plus the deterministic engine.

## Comparison

| Implementation | Rupee-exact result | Deterministic | Latency | Cost per 1,000 | Clause audit |
|---|---|---|---|---|---|
| Hand-coded rules | 489 structured cases, 0 mismatches against the locked suite | yes, 10 repeats | p50 0.089 ms | $0 | yes |
| Query-time LLM | FY 2024-25 sample 2/12 exact | no; 9 of 10 repeats failed on free-tier quota | p50 1456.98 ms | free tier $0; paid estimate $0.0644 | no |
| LLM-compiled rules | FY 2024-25 compile did not produce a runnable pack: ['rebate', 'new_slabs', 'old_slabs', 'caps'] | not applicable | compile call only | one compile call | no |

Language parser: 50 descriptions, 0 action mismatches, 0 rupee mismatches on compute cases, 0 answers that returned tax while asking or refusing.
Official calculator readings: 33. 8 readings differ from the Act; the engine follows the Act on those cases.
The 489 structured expected values were locked from the hand-coded engine after the golden cases and calculator readings were checked. They are a regression suite. Independent rupee checks are the golden cases and the calculator readings.

## FY 2025-26 change

Hand-coded rules: Added project_a/rules/fy2025_26.yaml. compute.py stayed the same. The check took 0.0092 seconds. At salary 12,75,000 the new-regime tax moved from 83200 to 0. Broken checks: 0. Silent failures: 0.

Query-time LLM: the same prompt was given the FY 2025-26 rule text. Exact matches: 1/6. Silent wrong answers: 4. Errors: 1.

LLM-compiled rules: Recompiled the FY 2025-26 rule text and ran the reviewed pack without an LLM. The change took 3.96 seconds. Exact matches: 0/6. Runnable without repair: False. Review differences against the hand pack: ['standard_deduction', 'rebate', 'new_slabs', 'old_slabs', 'caps']. Run errors: 6. Silent failures: 0.

## Final design

Ship the hand-coded year pack and the deterministic engine for every tax number. The plain-language parser stays rule-based. If a required fact is missing or contradictory, the service asks a question and returns no tax.
Do not let a query-time LLM compute tax. On the measured sample it is slower, it has no clause audit, and a wrong rupee amount comes back with no error.
An LLM draft of a year pack is not shipped as-is. On this run the compiled packs did not match the engine schema, so the reviewed hand pack remains the one the engine runs.
The next Budget is handled by adding a new year pack, re-running the golden thresholds for that year, and keeping the previous pack unchanged.
