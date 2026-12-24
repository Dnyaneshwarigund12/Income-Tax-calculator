# Decision matrix

Each choice is tied to the measured run in `project_a/eval/implementation_metrics.json` and `project_b/eval/metrics.json`.

| Component | Choice | Measurement |
|---|---|---|
| Tax calculation | rule | Hand-coded engine: 0 mismatches on 489 structured cases; p50 0.089 ms; deterministic True; audit yes. |
| Plain-language parsing | rule | 0 action mismatches on 50 descriptions; missing facts ask instead of guessing. |
| Query-time tax by LLM | not shipped | Sample exact matches 2/12; deterministic False; p50 1456.98 ms; no clause audit. |
| Year-pack drafting | rule, with LLM draft only after review | The measured compile drafts did not match the engine schema, so the hand-checked pack is the one that runs. |
| FY 2025-26 update | rule | New year pack only. Previous year pack stays in place. |
| Project B a Renamed or dropped column | rules | rules detect 1.0 FA 0.0; stats detect 1.0 FA 0.0; LLM detect 1.0 FA 1.0. |
| Project B b Column type change | rules | rules detect 1.0 FA 0.0; stats detect 1.0 FA 0.0; LLM detect 1.0 FA 0.0. |
| Project B c Date format switch | rules | rules detect 1.0 FA 0.0; stats detect 1.0 FA 0.0; LLM detect 1.0 FA 0.0. |
| Project B d Latitude and longitude swapped | rules | rules detect 1.0 FA 0.0; stats detect 1.0 FA 0.0; LLM detect 1.0 FA 0.0. |
| Project B e Exact duplicates | rules | rules detect 1.0 FA 0.0; stats detect 1.0 FA 0.0; LLM detect 0.0 FA 0.0. |
| Project B f Near-duplicates | stats | rules detect 0.0 FA 0.0; stats detect 1.0 FA 0.022; LLM detect 0.0 FA 0.0. |
| Project B g Null spike in one agency | stats | rules detect 0.0 FA 0.0; stats detect 1.0 FA 0.0; LLM detect 0.0 FA 0.0. |
| Project B h Closed date earlier than created date | rules | rules detect 1.0 FA 0.0; stats detect 1.0 FA 0.0; LLM detect 1.0 FA 0.0. |
| Project B i ZIP inconsistent with borough | rules | rules detect 1.0 FA 0.0; stats detect 1.0 FA 0.0; LLM detect 1.0 FA 0.0. |
| Project B j Complaint type inconsistent with descriptor | rules | rules detect 1.0 FA 0.0; stats detect 0.938 FA 1.0; LLM detect 0.75 FA 0.0. |
| Project B k Resolution contradicts status | rules | rules detect 1.0 FA 0.0; stats detect 1.0 FA 0.0; LLM detect 1.0 FA 0.0. |
| Project B l Personal data in free text | rules | rules detect 1.0 FA 0.0; stats detect 1.0 FA 0.0; LLM detect 1.0 FA 0.0. |
| Project B hybrid | hybrid | Caught 12 of 12 injected types. Default LLM calls: 0. Cost: $0. |

Rules win where the check is a schema, date, or arithmetic fact. Statistics win for near-duplicates and agency null spikes. The LLM is kept off the default path because the cheaper checks already meet the detection bar, and the sampled LLM review missed several exact checks.
