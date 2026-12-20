# MultiMWP v2 results

The seven primary runs contain 3,131 responses across eight arms. All runs use Gemma 3 1B. Each folder contains the raw journal, manifest, evaluated responses, CSV and Markdown summaries, and a reconciliation receipt.

| Arm | Run folder | Responses |
|---|---|---:|
| B1 random 42 and B4 Urdu similarity | [Combined](multimwp_v2_gemma3_1b/) | 808 |
| B2 random 43 | [Seed 43](multimwp_v2_gemma3_1b_seed43/) | 404 |
| B3 random 44 | [Seed 44](multimwp_v2_gemma3_1b_seed44/) | 404 |
| B5 zero-shot | [Zero-shot](multimwp_v2_gemma3_1b_zeroshot/) | 303 |
| A1 masked similarity | [Masked](multimwp_v2_gemma3_1b_maskedsim/) | 404 |
| A2 structure without MMR | [No MMR](multimwp_v2_gemma3_1b_structure_nommr/) | 404 |
| P structure with MMR | [Proposed](multimwp_v2_gemma3_1b_structure/) | 404 |

## Follow-up runs

| Arm | Run folder | Responses |
|---|---|---:|
| Development P-ur | [Urdu draft and similarity](multimwp_v2_gemma3_1b_structure_ur/) | 404 |
| Held-out B1 and B4 | [Random 42 and Urdu similarity](multimwp_v2_heldout_gemma3_1b/) | 480 |
| Held-out B5 | [Zero-shot](multimwp_v2_heldout_gemma3_1b_zeroshot/) | 180 |
| Held-out P | [Proposed](multimwp_v2_heldout_gemma3_1b_structure/) | 240 |

The [final audit](../reports/final/audit.json) covers 4,435 responses across 11 folders. The [follow-up analysis](../reports/final/local_runs.md) reports the 404 additional development responses and 900 held-out responses separately. The [smoke tests](live_smoke/) supply model verification receipts and are excluded from accuracy. The [earlier experiments](../REPRODUCE_BASELINE.md) have separate journals here. Synthetic outputs remain in the [archive](../archive/README.md).
