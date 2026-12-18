# Configuration index

## Final MultiMWP v2 runs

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

## Historical pilot and v1

All other YAML files are historical pilot or v1 configurations. Their outputs are in `archive/results/`. Do not rerun them into `results/`, since that would mix historical work with the final MultiMWP v2 runs.
