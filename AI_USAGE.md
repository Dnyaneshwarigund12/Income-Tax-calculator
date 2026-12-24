# AI usage

Tools used: Cursor agent for implementation and review, and Gemini free tier for the Project A experiments and the sampled Project B review.

What the tools did:
- Drafted and revised the tax engine, parser, Project B detectors, tests, and pages.
- Ran the query-time tax experiment and the year-pack compile experiment.
- Reviewed small Project B samples for the 12 injected problem types.

What stayed outside the model:
- Ship-path tax is computed by the year pack and the Python engine.
- Project B alerts on the default path come from rules and statistics.

One place the AI was wrong:
On case Q02, the query-time model returned old tax 0 and new tax 0. The engine amounts were 13000 and 0. The miss was caught by comparing the model JSON with the hand-coded engine on the same structured input.
