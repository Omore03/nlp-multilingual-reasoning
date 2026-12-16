# MultiMWP bilingual math data

This folder contains a 240-demonstration pool and a separate 101-question development set for the Urdu–English math reasoning project. It does not alter the frozen GSM8K pilot.

| File | Contents |
| --- | --- |
| `demo_pool.jsonl` | Active pool of 240 bilingual worked demonstrations; all have `verified: true` based on Hussain's confirmation |
| `dev.jsonl` | Active pool of 101 disjoint bilingual development questions and numeric keys; all have `verified: true`, `review_status: reviewed`, and `answer_review_status: correct` based on Hussain's confirmation |
| `dev_additions_70_verified.jsonl` | 70 newly authored bilingual questions, five numeric variants of each of 14 story families |
| `dev_31_archive.jsonl` | The earlier 31-question development set, retained byte-for-byte for prior-run comparison |
| `dev_expansion_manifest.json` | Counts, review basis, checks, and analysis limits for the 70 additions |
| `additions_153_verified.jsonl` | The 153 one-operation additions within the active pool |
| `demo_pool_87_archive.jsonl` | The earlier verified 87-item pool, retained for traceability |
| `selection_manifest.json` | Source rows and split rules for the original 87-demo/31-dev selection |
| `expansion_manifest.json` | Source rows and operation counts for the 153 additions |

The first selection used 87 demonstrations and 31 development questions from 296 screened multi-operation candidate rows. The demonstration expansion added 153 one-operation demonstrations: 40 addition, 40 subtraction, 36 multiplication, and 37 division. The later development expansion added 70 newly authored questions. IDs are unique and disjoint across the active demonstration and development files.

Hussain confirmed verification of the initial 87 demonstrations on 4 December 2026, the 153 additions on 5 December 2026, and all 101 active development questions as reviewed and correct on 16 December 2026. The explicit review fields record that confirmation. Arithmetic and bilingual digit agreement were checked automatically for the additions. The original `src.data.validate` is hard-coded for the 18-demo/10-dev GSM8K pilot, so it must be adapted before treating its output as validation of this new dataset.

The 70 new questions come from 14 story templates, with five numeric variants each. Report this family structure in any analysis; the variants do not represent 70 independent story types. Previously reported 31-question results belong to `dev_31_archive.jsonl` and must not be silently compared to a new 101-question run.

## Running a new experiment

1. Create a new config with `demo_path: data/processed/multimwp_v1/demo_pool.jsonl`, `dev_path: data/processed/multimwp_v1/dev.jsonl`, and a fresh output path and experiment identity. Do not resume an older 31-question journal against this data.
2. For a random-only smoke test, use `strategies: [random]`, `selector: src.selection.select:select_examples`, and `selector_version: rayyan-random-sorted-ids-sha256-per-query-v1`, as in the project's random seed-check config.
3. For semantic similarity, generate genuine Urdu question embeddings for the 240 demonstrations and 101 development questions. Neither the archived 18/10 pilot plan nor any 31-question MultiMWP plan covers the new questions. Freeze a new selection plan and experiment identity.
4. Update the dataset validation and review receipt to the new counts, then run a small smoke test before full inference.

Source: [OmegaGamage/multiMWP](https://github.com/OmegaGamage/multiMWP/tree/master/dataset), files `Simple-English.txt`, `Simple-Urdu.txt`, and `Simple-Equations.txt`. Their Git blob SHAs are recorded in `expansion_manifest.json`. The [MultiMWP dataset card](https://huggingface.co/datasets/NLPC-UOM/MultiMWP) lists CC BY 4.0. Cite Gamage et al., “A Multilingual Dataset (MultiMWP) and Benchmark for Math Word Problem Generation,” 2025, DOI: 10.1109/TASLPRO.2025.3552936.

Public MultiMWP questions may have appeared in model training. Use a separately withheld set of newly written bilingual problems for a contamination-sensitive final claim.
