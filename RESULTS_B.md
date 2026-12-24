# Project B results

Dataset: user-supplied NYC 311 export. The assignment asked for calendar year 2023; this extract was created in December 2026.
Numbers below are written by `python -m project_b`.

## 1. Raw-data profile

- Rows: 102857
- Clean rows: 100870
- Closed before created: 79; examples ['71560577', '71570313', '71550358', '71550356', '71550332']
- ZIP/borough mismatches: 7; examples ['71555480', '71527618', '71495146', '71486137', '71479360']
- Missing coordinates: 1504; examples ['71564216', '71565565', '71568353', '71569482', '71565576']
- Duplicate unique keys: 0
- Phone-pattern rows: 3115; examples ['71560577', '71570313', '71568952', '71567476', '71561962']
- Email-pattern rows: 12; examples ['71559132', '71515535', '71499327', '71504028', '71504036']
- Name-pattern rows: 0
- Created-date formats: {'%m/%d/%Y %I:%M:%S %p': 102852, 'missing': 5}

Phone-pattern hits are a screening count. Examples are unique keys only.

## 2-4. Injector and detector measurement

Detection bar: 0.80. False-alarm bar: 0.05. Rules and statistics cost $0 per million rows. LLM figures, when run, are a sampled estimate.

| Problem | Rules detect | Stats detect | LLM detect | Rules FA | Stats FA | LLM FA | Winner |
|---|---:|---:|---:|---:|---:|---:|---|
| a Renamed or dropped column | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 1.0 | rules |
| b Column type change | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | rules |
| c Date format switch | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | rules |
| d Latitude and longitude swapped | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | rules |
| e Exact duplicates | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | rules |
| f Near-duplicates | 0.0 | 1.0 | 0.0 | 0.0 | 0.022 | 0.0 | stats |
| g Null spike in one agency | 0.0 | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | stats |
| h Closed date earlier than created date | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | rules |
| i ZIP inconsistent with borough | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | rules |
| j Complaint type inconsistent with descriptor | 1.0 | 0.938 | 0.75 | 0.0 | 1.0 | 0.0 | rules |
| k Resolution contradicts status | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | rules |
| l Personal data in free text | 1.0 | 1.0 | 1.0 | 0.0 | 0.0 | 0.0 | rules |

Rule throughput: 9847.9 rows/second.
Statistical throughput: 11511.4 rows/second.
Each alert names the problem, the detector, the evidence, and example row ids.

## 5. Hybrid pipeline

Rules run on every row. Statistics run per batch for near-duplicates and null spikes. The LLM is reserved for sampled review of semantic flags.
Hybrid caught injected problems: {'a': True, 'b': True, 'c': True, 'd': True, 'e': True, 'f': True, 'g': True, 'h': True, 'i': True, 'j': True, 'k': True, 'l': True}
Clean holdout alerts: 1. Hybrid cost on this run: $0. LLM calls in the default hybrid: 0.
LLM sample status: ran; calls 24.

## 6. Scale

At 50 million rows a day across 120 customers, a per-row LLM review is the first cost that fails. Even 1% review is 500,000 calls a day per customer fleet slice, and the measured free-tier latency is far above the rule path.
What changes at that scale: customer-specific schema contracts replace hard-coded 311 names; rules compile to columnar scans partitioned by customer and day; null spikes and duplicate rates run on aggregates; the LLM receives a daily cap and only sees rows already flagged for descriptor conflict, status contradiction, or residual personal-data text.
A CFO-facing gate also needs a false-alarm budget. A detector that is cheap but noisy will be switched off.
