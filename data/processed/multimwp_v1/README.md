# MultiMWP bilingual math data candidate splits

This folder contains separate demonstration and development sets for the Urdu–English math reasoning project. It is ready to commit to GitHub as a **candidate data package**. It does not replace the frozen 18-demo/10-dev pilot.

| File | Contents |
| --- | --- |
| `demo_pool.jsonl` | 87 bilingual questions with numeric answers and generated worked steps in English and Urdu |
| `dev.jsonl` | 31 separate bilingual questions with numeric answer keys; no worked solution is exposed to the prompt |
| `selection_manifest.json` | 1-based source row IDs, selection and split rules, and excluded intake rows |
| `additions_153_pending_review.jsonl` | 153 further bilingual one-step candidates; `verified: false` until Hussain reviews them |
| `demo_pool_240_candidate.jsonl` | The 87 verified demonstrations plus 153 pending-review candidates; do not use for real inference yet |
| `expansion_manifest.json` | Source rows and review state for the 240-item candidate pool |

All 296 screened source rows were marked reviewed on the user's 4 December 2026 confirmation. Of those, 118 were conservatively selected for this package. Rows outside the selected set were **not all judged wrong**; many were set aside because of questionable source wording or equations, non-integer answers, near-duplicate stories, or limited fit with the project's exact-numeric task. English/Urdu digit multiset agreement and arithmetic were checked automatically for included rows. Related source-story variants were assigned to the same split.

The user confirmed verification of all demonstrations, including the generated `reasoning_en` and `reasoning_ur` arithmetic steps, and every demonstration now has `verified: true`. Both JSONL files pass the project's generic record loader. The project's old `src.data.validate` is hard-coded for its original 18/10 GSM8K pilot and must be adapted for this package rather than run unchanged.

## Expansion toward 240 demonstrations

An additional 153 one-operation MultiMWP rows were screened from the same source files: 40 addition, 40 subtraction, 36 multiplication, and 37 division. They have aligned English/Urdu digit multisets, arithmetic answers matching their source equations, distinct IDs, and no close English wording match to a development question above the screening threshold. The newly generated English and Urdu explanations **have not been reviewed by Hussain**, so these rows are `verified: false`. The combined 240-item file is a review candidate and the runner will reject it as real data. Review/correct each new question, translation, answer and explanation, then change only approved additions to `verified: true` before using a 240-item pool. The 31 development problems remain unchanged.

## Integrating into the project

1. Commit `demo_pool.jsonl`, `dev.jsonl`, and `selection_manifest.json` under a **new** directory such as `data/processed/multimwp_v1/`. Keep the original pilot data unchanged. Include this README for source credit and limitations.
2. Create a new experiment config with `demo_path: data/processed/multimwp_v1/demo_pool.jsonl`, `dev_path: data/processed/multimwp_v1/dev.jsonl`, and a **new** `output_path`. Do not resume any pilot result journal against this data.
3. For an initial random-only run, set `strategies: [random]`, `selector: src.selection.select:select_examples`, and `selector_version: rayyan-random-sorted-ids-sha256-per-query-v1` as in the project's seed-check config. Keep the model settings appropriate to the machine running it.
4. Before comparing semantic similarity, regenerate genuine Urdu question embeddings for these 87 demonstrations and 31 development questions. The archived `approved_plan.json` and encoder cache are tied to the old 18/10 pilot and cannot be reused. Freeze a new selection plan and use a new experiment identity.
5. Update the dataset validation code and review receipt for 87/31 instead of the hard-coded old pilot counts. Run the validation and a small smoke test before collecting the full experiment.

Source: [OmegaGamage/multiMWP](https://github.com/OmegaGamage/multiMWP/tree/master/dataset), files `Simple-English.txt`, `Simple-Urdu.txt`, and `Simple-Equations.txt`; source blob SHAs and intake findings are in the [intake audit](../multimwp_intake_audit.md). The [MultiMWP dataset card](https://huggingface.co/datasets/NLPC-UOM/MultiMWP) states CC BY 4.0. Cite Gamage et al., “A Multilingual Dataset (MultiMWP) and Benchmark for Math Word Problem Generation,” 2025, DOI: 10.1109/TASLPRO.2025.3552936.

Public MultiMWP questions may have appeared in model training. Use a separately withheld set of newly written bilingual problems for a contamination-sensitive final claim.
