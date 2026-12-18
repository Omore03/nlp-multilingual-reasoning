# Technical audit of the final integration (18 Dec 2026)

This is an independent check of Rayyan Hasib's implementation archive (`nlp-multimwp-gemma_2026-12-17.zip`) and of the
remote branches, carried out before they were consolidated into `final-project-integration`. The audit was AI-assisted
(Claude Code) under Muhammad Ammar Anees's direction. Machine-readable results are in `reports/final/audit.json`.

The branch heads below describe the pre-integration snapshots. Section references follow the [original experiment plan](../archive/FINAL_PROJECT_README.md). The [current results index](../results/README.md) lists the published runs. Saad approved the [parser and cutoff policy](parser_change_2026-11-25.md) on 18 December.

## 1. Branch and archive relationship

| Source | Head | Content |
|---|---|---|
| `main` | `01f5247` | GSM8K pilot (80 configurations, 31B hosted) |
| `intermediate-stage` | `02ddf19` | Consolidated intermediate baseline (25 Nov) |
| `Hussain` | `1997a54` | MultiMWP v1: 240 pool, 101 dev; last commit adds `review_status`/`answer_review_status` to the dev rows |
| `multimwp-v2-quality` | `182faac` | v2 corrections (162), rebuilt on Hussain's reviewed dev, Hussain's approval recorded |
| Rayyan's ZIP | (no `.git`) | Superset of `multimwp-v2-quality`, compared file by file with SHA-256 |

- 327 tracked files in the ZIP are byte-identical to `182faac`. None are missing. Two differ:
  `FINAL_PROJECT_README.md` (status notes) and `src/inference/runner.py` (1.4.0 → 1.6.0, reviewed below).
- 195 files are new: configs, selectors, scripts, tests, plans, embedding caches, journals and reports.
  `__pycache__` and `.DS_Store` were excluded. No `.env` was present.
- A correction to the review of 17 Dec: the review-flag edits to `multimwp_v1/dev.jsonl` were not made by Rayyan.
  They are Hussain's own commit `1997a54` on `Hussain`. Only review fields changed; no question, answer or ID changed.
  No experiment used that file: the v1 runs used `dev_31_archive.jsonl`, which is unchanged.

## 2. Runner change 1.4.0 → 1.5.0 → 1.6.0

- **1.5.0** (B1+B4, B5): added the `REAL_DATASETS` registry, so real runs may use the MultiMWP files with dataset-specific counts, and removed the 10-question limit on `--question-limit`.
- **1.6.0** (B2, B3, P, A1, A2): added the `PROPOSED_STRATEGIES` allow-list.
- The 1.5.0 source is recovered in `archive/runner_1.5.0/` and verified byte-identical by hash against both run manifests.
- **Comparability check:** all 3,131 logged prompts were rebuilt byte-for-byte from the current templates (0 mismatches).
  Decoding settings, model digest and data fingerprints are identical across all arms. The version change does not
  affect prompts or decoding.

## 3. Dataset (MultiMWP v2)

All checks passed:

- 240 pool items (153 single-step, 87 multi-step), all `verified: true`.
- 101 dev questions = 31 original + 70 authored. The 70 come from 14 families with 5 variants each.
- IDs are unique and the pool and dev set are disjoint. No masked-text duplicates between pool and dev.
- Every authored answer recomputes from `answer_expression` and `parameters`.
- Every original answer matches its source equation. The source is `Simple-Equations.txt`, blob `add26986…`, which matches the v1 manifest.
- Every pool answer matches the last step of its worked solution.
- English and Urdu numbers agree for all 341 items.
- 162/162 corrections are approved (Hussain Baqar, 16 Dec 2026).

The frozen v1 and GSM8K files were not modified by the integration.

## 4. Proposed selector

Checked against `FINAL_PROJECT_README.md` §5:

| Item | Finding |
|---|---|
| Weights | 0.6 F1(ops) + 0.4 step agreement; 1.0 struct + 0.5 sim; MMR penalty 0.5, exactly as planned |
| Tie-break | Scores rounded to 10 decimals, then the smaller ID wins |
| k | Two demos per question, identical across the four conditions (checked on every record) |
| Query structure | From the 1B model's own zero-shot E-E-E answer (B5). Dev records are cut to `{id, question_en, question_ur}` on load, so gold `answer`, `answer_expression` and `parameters` are never read |
| Pool structure | From `reasoning_en`; every pool item parses |
| Masking | Numbers → `N`; names → `PERSON` (capitalised non-initial words plus a fixed name list read from question text) |
| Encoder | `paraphrase-multilingual-mpnet-base-v2` @ `4328cf26`; masked-English cache `d3a6308b…` (279 vectors) |
| Fallback | Step-count term only; 0 of 101 questions needed it |
| Plan provenance | Plans record input-file hashes, cache hash, draft-journal hash, and the configuration; the run manifests pin the plan hash |
| Determinism | Baseline plan re-freezes byte-identical. The structure plan re-freezes with identical selections; 23 logged scores differ by ≤ 1×10⁻⁶ between macOS and Linux (§5 of REPRODUCE_FINAL.md) |
| Leave-one-out | The pool check skipped on 17 Dec was run offline on 18 Dec: P retrieves a same-operation demo for 98.9% of picks vs 34.7% (A1) and 11.3% (random) |

**Disclosed deviation.** The draft parser's text cleaning was widened after looking at the B5 drafts. It now handles
LaTeX `\frac`, `\times` and `\text{}`, markdown `**`, and unit words. Coverage rose from 68 to 101 of 101. Timestamps
confirm B5 finished at 19:40 UTC on 16 Dec, and the first P request was at 21:25 UTC. No gold answers or accuracy
were involved.

## 5. Experimental runs

All eight arms passed every check in `scripts/audit_final.py`:

| Arm | Folder | Responses | Runner | Correct | Length-capped | Parse missing / ambiguous | Distinct demos |
|---|---|---|---|---|---|---|---|
| B1 | `multimwp_v2_gemma3_1b` (random) | 404 | 1.5.0 | 213 | 18 | 19 / 3 | 141 |
| B4 | `multimwp_v2_gemma3_1b` (similarity) | 404 | 1.5.0 | 221 | 14 | 14 / 2 | 69 |
| B2 | `multimwp_v2_gemma3_1b_seed43` | 404 | 1.6.0 | 206 | 12 | 12 / 3 | 145 |
| B3 | `multimwp_v2_gemma3_1b_seed44` | 404 | 1.6.0 | 189 | 21 | 21 / 0 | 137 |
| B5 | `multimwp_v2_gemma3_1b_zeroshot` | 303 | 1.5.0 | 175 | 25 | 24 / 4 | — |
| P | `multimwp_v2_gemma3_1b_structure` | 404 | 1.6.0 | 245 | 16 | 16 / 0 | 52 |
| A1 | `multimwp_v2_gemma3_1b_maskedsim` | 404 | 1.6.0 | 205 | 15 | 16 / 1 | 60 |
| A2 | `multimwp_v2_gemma3_1b_structure_nommr` | 404 | 1.6.0 | 243 | 9 | 9 / 3 | 49 |

- **Total:** 3,131 responses in 7 folders.
- **Run integrity:** 0 failed calls, 0 duplicates, 0 missing configurations. Each arm has one run identity, and every reconciliation receipt reads `complete: true`.
- **Model and decoding:** Ollama `gemma3:1b`, digest `97558784…`, Q4_K_M; temperature 0, top-p 1, seed 42, 2048 max tokens, context 4096.
- **Selection seeds:** 42 for B1, B4, B5, P, A1 and A2; 43 for B2; 44 for B3.
- **Demo reuse:** P uses demo 2825 for 37 of 101 questions; A2 uses demo 2690 for 38.
- SHA-256 of every journal, evaluated file, manifest and receipt is in `reports/final/audit.json`.

## 6. Evaluation and statistics

- `scripts/final_analysis.py` regenerated every output byte-identical to Rayyan's originals.
- Independent rescoring with `src.evaluation.metrics.score_record` reproduces all accuracies.
- The exact Wilcoxon implementation agrees with a 200,000-draw sign-flip test (P: 2.08×10⁻⁵ vs 2.0×10⁻⁵).
  McNemar agrees with SciPy's `binomtest` to 6×10⁻¹⁷, and Holm was checked by hand in a regression test.
- **Supplementary, post-hoc results** (`reports/final/supplementary.md`):
  - Clustering the 31 original questions by equation pattern leaves P's CI almost unchanged ([+5.2, +15.8]).
  - A cluster-level sign-flip test with 31 clusters gives p = 0.029, weaker than the question-level test.
  - The effect is clear on the 70 authored questions (+11.8 points) but not significant on the original 31 alone (+7.5, p = 0.13).
  - P vs zero-shot on the three shared conditions: 184 vs 175 of 303, p = 0.30. P is better only in U-U-U (Holm p = 0.002).
  - The random seeds span 5.9 points. P is 7.9 points above the best seed.

## 7. Error analysis (M7)

- **Sample:** 80 failures, 10 per condition, for both P and B4 (seed 20261219).
- **Deterministic flags:** truncation, repetition, parse status, gold present in the response, arithmetic
  mismatches, operation multisets, and numbers copied from the demos.
- **Labels:** two independent AI reviewers labelled every item (agreement 68/80, Cohen's κ = 0.79), and an AI
  adjudicator settled the other 12. The project owner subsequently reviewed and approved all 80 revised classifications. The agreement figures refer to the initial reviews.
- **Bug fixed:** the adjudicator found that the arithmetic flag ignored a leading minus (`-5 + 18 = 13` was flagged).
  The extractor was fixed and a regression test added. The flags changed for 3 items; the sampled items did not change.

## 8. Tests

- 319 of 319 of Rayyan's tests pass with the pinned requirements.
- 4 regression tests were added (`tests/test_final_integration.py`), giving 323 in total.
- Earlier, the run without `httpx` failed at collection because of the missing package, not because of the code.

## 9. Known limitations and open items

These are listed in `report_final/FACT_SHEET.md` (Limitations). The open items are:

- The planned A2b Urdu-masking ablation and the 4B ceiling were not run. Running them would require new inference
  on a machine with Ollama, and the deadline did not justify it.
- The 1.5.0 runner source is recovered in `archive/runner_1.5.0/`.
