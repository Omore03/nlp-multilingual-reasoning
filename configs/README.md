# Configuration index

The [results index](../results/README.md) maps the seven primary and four follow-up configurations to 4,435 evaluated responses.

## Primary MultiMWP v2 runs

| Config | Arm | Output |
|---|---|---|
| `multimwp_v2_pilot_ollama_gemma3_1b.yaml` | B1 and B4 | `results/multimwp_v2_gemma3_1b/` |
| `multimwp_v2_seedcheck_ollama_gemma3_1b_seed43.yaml` | B2 | `results/multimwp_v2_gemma3_1b_seed43/` |
| `multimwp_v2_seedcheck_ollama_gemma3_1b_seed44.yaml` | B3 | `results/multimwp_v2_gemma3_1b_seed44/` |
| `multimwp_v2_zeroshot_ollama_gemma3_1b.yaml` | B5 | `results/multimwp_v2_gemma3_1b_zeroshot/` |
| `multimwp_v2_maskedsim_ollama_gemma3_1b.yaml` | A1 | `results/multimwp_v2_gemma3_1b_maskedsim/` |
| `multimwp_v2_structure_nommr_ollama_gemma3_1b.yaml` | A2 | `results/multimwp_v2_gemma3_1b_structure_nommr/` |
| `multimwp_v2_structure_ollama_gemma3_1b.yaml` | P | `results/multimwp_v2_gemma3_1b_structure/` |

## Smoke, mock and test fixtures

| Configs | Output |
|---|---|
| `live_smoke.yaml`, `mock.yaml`, `mock_smoke.yaml` | `results/live_smoke/`, `results/mock/` |
| `ollama_gemma3_1b_smoke.yaml`, `ollama_gemma3_4b_smoke.yaml`, `openrouter_live_smoke.yaml` | `results/live_smoke/` |

## Local confirmatory runs (docs/LOCAL_RUNS_PLAN.md)

| Config | Arm | Output |
|---|---|---|
| `multimwp_v2_structure_ur_ollama_gemma3_1b.yaml` | P-ur (dev) | `results/multimwp_v2_gemma3_1b_structure_ur/` |
| `multimwp_v2_heldout_zeroshot_ollama_gemma3_1b.yaml` | Held-out B5 (and P's drafts) | `results/multimwp_v2_heldout_gemma3_1b_zeroshot/` |
| `multimwp_v2_heldout_pilot_ollama_gemma3_1b.yaml` | Held-out B1 and B4 | `results/multimwp_v2_heldout_gemma3_1b/` |
| `multimwp_v2_heldout_structure_ollama_gemma3_1b.yaml` | Held-out P | `results/multimwp_v2_heldout_gemma3_1b_structure/` |

## Historical pilot and v1

All other YAML files are historical pilot or v1 configurations. Their outputs are already in `results/` (GSM8K pilot
and `results/multimwp_gemma3_*`, MultiMWP v1). Do not rerun them; they write into those historical result folders.
