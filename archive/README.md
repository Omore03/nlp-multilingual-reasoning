# Earlier experiments and project records

The [current study](../README.md) uses MultiMWP v2. The earlier experiments are back in the active tree. This archive retains superseded plans, maintenance tools and excluded examples. Dates, commands, links, pending tasks and test counts in the snapshots describe the project at the time. Use the [current reproduction guide](../docs/REPRODUCE_FINAL.md) for the final experiment.

| Stage | Evidence |
|---|---|
| GSM8K pilot, 10 questions | [Baseline report](../reports/baseline_2026_11_25/baseline_report.pdf), [completion record](../BASELINE_COMPLETION_REPORT.md), [audit evidence](../evidence/baseline_2026_11_25/), [reproduction](../REPRODUCE_BASELINE.md) |
| MultiMWP v1, 31 questions | [Comparison](../reports/multimwp_full/report.pdf), [zero-shot](../reports/multimwp_zeroshot/report.pdf), [journals](../results/) under `multimwp_gemma3_*` |
| Planning and integration | [Design history](FINAL_PROJECT_README.md), [run log](../docs/multimwp_v2_run_status.md), [submission checklist](REMAINING_WORK.md) |

The original MGSM and four-shot plan was superseded. The v2 journals are committed, the leave-one-out check was completed, and the parser decision is recorded in the [policy](../docs/parser_change_2026-11-25.md). The original bundle instructions predate later changes to main.

## Inspect the original layout

For offline analysis use the [baseline guide](../REPRODUCE_BASELINE.md). Archived scripts resolve paths relative to the original repository. Use this exact pre-cleanup snapshot in a fresh directory from a clone with full history. The snapshot also restores the original document links, configs and script locations.

```bash
git clone --no-checkout https://github.com/Omore03/nlp-multilingual-reasoning.git nlp-historical
git -C nlp-historical switch --detach d1c6fb770a502582f43023945c3939dcfb3dfd85
cd nlp-historical
```

Follow the historical reproduction guide there. Avoid running archived maintenance scripts against the current checkout. In particular, `update_verification.py` assumes the November README layout.

The active tree retains original data, frozen plans, configs, model receipts and shared utilities used by validation and regression tests. Historical outputs, including aborted attempts and synthetic fixtures, are excluded from final scores.
