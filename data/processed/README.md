# Processed datasets

The final experiment uses [MultiMWP v2](multimwp_v2/README.md). [MultiMWP v1](multimwp_v1/README.md) supplies the inputs for rebuilding v2.

The [held-out split](multimwp_v2_heldout/manifest.json) reserves 60 of the 240 v2 demonstrations for evaluation and leaves 180 for retrieval. The 101 development questions stay separate.

## GSM8K pilot

`demo_pool.jsonl` contains 18 approved bilingual GSM8K training demonstrations. `dev.jsonl` contains 10 separate reviewed training questions. Both use the runner's agreed schema.

Demos 4 and 5 remain false and live separately under `data/review/`. Review evidence and arithmetic checks are documented in [dataset notes](../../archive/docs/dataset_notes.md).

Run `python -m src.data.validate` from the repository root. These are real-source records, not synthetic fixtures. Preserve the GSM8K license and provenance.
