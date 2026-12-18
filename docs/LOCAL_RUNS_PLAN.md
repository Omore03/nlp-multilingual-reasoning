# Local confirmatory runs: plan fixed before running

Written 18 Dec 2026, before any of these runs. Everything below (data, selection plans, configs, analysis code) is
committed before the model sees a single prompt. Selectors, weights, the draft parser and the statistics are the ones
used on the dev set; none of them may change after results are seen.

## Why these runs

The main results leave two open questions:

1. **Language confound.** P differs from the Urdu-similarity baseline B4 in two ways at once: its query structure
   comes from an English zero-shot draft, and its similarity uses masked English text. P's gain could come from the
   English input rather than from structure matching.
2. **No held-out evaluation.** P's weights, the draft parser and the analysis were all settled on the same 101 dev
   questions, and 70 of those come from 14 templates.

## Run 1: P-ur on the dev set (404 calls)

P with no English question text anywhere in selection:

- Query structure is parsed from the Gemma 3 1B zero-shot **U-U-E** draft. The model read only the Urdu question; the
  draft already exists in `results/multimwp_v2_gemma3_1b_zeroshot/`.
- Similarity is cosine over **raw Urdu** question embeddings, the cache B4 uses.
- Scoring, weights, MMR and tie-breaking are identical to P.

The plan is `data/selection/multimwp_v2_structure_ur_plan.json`, built by `scripts/freeze_structure_variant.py`. The
config is `configs/multimwp_v2_structure_ur_ollama_gemma3_1b.yaml`. Strategy name: `structure_ur`.

Comparisons, all on the 101 dev questions:

| Comparison | Test |
|---|---|
| P-ur vs mean of random seeds 42/43/44 | Same as the dev primary: exact Wilcoxon, family-clustered bootstrap |
| P-ur vs B4 | Same statistics, plus McNemar per condition with Holm correction |
| P-ur vs P | McNemar per condition with Holm correction |

Reading the result: if P-ur is close to P, the gain does not depend on English input. If P-ur falls to B4's level,
the English draft and text carry the gain.

## Run 2: held-out split (900 calls)

`scripts/make_heldout_split.py` builds the split deterministically from committed files:

- **Source.** The questions come from the v2 demonstration pool: human-written MultiMWP problems, none templated, never
  used as queries.
- **Near-duplicates kept together.** Items are linked when their raw Urdu embeddings have cosine > 0.90 or their masked
  English text is identical. Each linked group goes wholly to test or wholly to the pool, so the maximum test-to-pool
  cosine is ≤ 0.90.
- **Size.** 60 test questions: 36 single-step and 24 multi-step, sampled with seed 20261218. That leaves 180 candidate
  demonstrations.

Arms, all Gemma 3 1B with the same model block and decoding as the dev runs:

| Arm | Config | Calls |
|---|---|---|
| B5 zero-shot (3 conditions); also supplies P's E-E-E drafts | `multimwp_v2_heldout_zeroshot_ollama_gemma3_1b` | 180 |
| B1 random seed 42 and B4 raw-Urdu similarity | `multimwp_v2_heldout_pilot_ollama_gemma3_1b` | 480 |
| P structure-aware | `multimwp_v2_heldout_structure_ollama_gemma3_1b` | 240 |

**Plan freezing.** The B1 and B4 plan is frozen now (`data/selection/multimwp_v2_heldout_plan.json`). The P plan can
only be frozen after the held-out zero-shot run, because it needs the E-E-E drafts. That step is
`scripts/freeze_heldout_selection.py --structure`; it is deterministic, loads no encoder, and reads no gold answers.

**Primary test.** P vs B1, measured as the per-question number of conditions solved, averaged over the four conditions.
It uses an exact two-sided Wilcoxon test and a 95% bootstrap with 10,000 resamples, clustered by near-duplicate group
(56 clusters), at α = 0.05. This is the dev primary, except that only one random seed is run on the held-out split.

**Secondary tests:**

- P vs B4: Wilcoxon, plus McNemar per condition with Holm correction.
- P vs B5 over the three zero-shot conditions: Wilcoxon, plus McNemar with Holm correction.
- B4 vs B1.

**Power.** With 60 questions, power is limited. A null result does not show that there is no effect; report the
confidence interval.

## Rules

- **Every outcome is reported**, whichever way it goes. `scripts/local_runs_analysis.py` writes
  `reports/final/local_runs.{json,md}` and marks missing or incomplete arms as such.
- **No rerun except to resume** an interrupted journal (`--resume`). No change to data, plans, configs, selectors or
  the parser after a run starts.
- **Same machine and model** as the dev runs: Ollama `gemma3:1b`, digest `97558784…8c0c8e58ba7c`, which the backend
  enforces.

## Dropped

Extra generation seeds. Decoding is greedy (temperature 0), so the Ollama seed has no effect on the output.
