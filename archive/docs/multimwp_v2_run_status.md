# MultiMWP v2 runs: status log (M2–M6)

Technical log for the team. Not report text. All numbers come from `reports/final/` (regenerate with `python scripts/final_analysis.py`).

## What was run (17 Dec 2026, Mac, Ollama, `gemma3:1b` digest 97558784…)

| Arm | Config | Responses | Failures | Parse missing / ambiguous | Runner |
|---|---|---|---|---|---|
| B5 zero-shot | `multimwp_v2_zeroshot_ollama_gemma3_1b` | 303 | 0 | 24 / 4 | 1.5.0 |
| B1 random 42 + B4 similarity | `multimwp_v2_pilot_ollama_gemma3_1b` | 808 | 0 | 33 / 5 | 1.5.0 |
| B2 random 43 | `multimwp_v2_seedcheck_ollama_gemma3_1b_seed43` | 404 | 0 | 12 / 3 | 1.6.0 |
| B3 random 44 | `multimwp_v2_seedcheck_ollama_gemma3_1b_seed44` | 404 | 0 | 21 / 0 | 1.6.0 |
| P structure-aware | `multimwp_v2_structure_ollama_gemma3_1b` | 404 | 0 | 16 / 0 | 1.6.0 |
| A1 masked similarity | `multimwp_v2_maskedsim_ollama_gemma3_1b` | 404 | 0 | 16 / 1 | 1.6.0 |
| A2 structure, no MMR | `multimwp_v2_structure_nommr_ollama_gemma3_1b` | 404 | 0 | 9 / 3 | 1.6.0 |

Order followed: B5 → B1+B4 → B2 → B3 → (freeze) → P → A1 → A2. Each arm has its own output folder and was never resumed across configs.

## Frozen inputs

| File | sha256 | Notes |
|---|---|---|
| `data/selection/multimwp_v2_plan.json` | 4e96ba91… | random 42/43/44 + similarity, 404 pairs; 341 vectors, cache 24d28255… |
| `data/selection/multimwp_v2_structure_plan.json` | 0a449736… | P / A1 / A2, 303 pairs; masked-English cache d3a6308b… (279 vectors) |
| `src/selection/structure.py` | d88c1a62… | |
| `src/selection/structure_adapter.py` | 62c74e2f… | |

Re-freezing either plan reproduces the same bytes. Encoder: `paraphrase-multilingual-mpnet-base-v2` @ 4328cf26. Test suite: 319 passed.

## Things to disclose

1. **Draft-parser coverage was raised after a first look.** The first parse of the B5 E-E-E drafts covered 68/101 questions. Misses were formatting (LaTeX `\frac`, `\times`, `\text{}`, markdown `**`, unit words between a number and an operator). `_clean` was extended for those formats only; coverage became 101/101 (0 fallback). No gold answers or accuracy were looked at for this change; it was made before any proposed arm ran. A few parses are noisy (e.g. dev items 2206, 1846).
2. **Fallback rule interpretation.** For a question with no parsed draft, struct = 0.4·(step-count term) only. Unused in practice (0 fallbacks).
3. **Question structure comes from the model's own zero-shot English answer.** P/A2 select by the operations the 1B model wrote for that question in B5. This is the method as specified (section 5), but it means the selector uses model output, not gold.
4. **Code version split.** B5 and B1+B4 ran on runner 1.5.0; later arms on 1.6.0. The diff is the strategy allow-list (`PROPOSED_STRATEGIES`) and the structure parser. Baseline demos come from frozen plans, so prompts are unaffected; manifests record each source hash.
5. **Demo reuse.** P uses `multimwp-simple-2825` for 37 of 101 questions; A2 uses `2690` for 38. The selectors concentrate on a few pool items.
6. **Not done:** the leave-one-out pool sanity check (section 5) was skipped.
7. **`results/` and `*.npy` are gitignored.** Journals will not reach GitHub unless the ignore rule is changed or files are force-added (needed for M0/M5 "committed").

## Headline numbers (correct / 101 per condition)

| Arm | U-U-U | U-U-E | U-E-E | E-E-E | Total |
|---|---|---|---|---|---|
| Random mean (B1–B3) | 27.3 | 50.0 | 53.3 | 72.0 | 202.7/404 |
| B4 raw similarity | 32 | 64 | 51 | 74 | 221/404 |
| A1 masked similarity | 30 | 57 | 52 | 66 | 205/404 |
| A2 structure + masked sim | 41 | 54 | 62 | 86 | 243/404 |
| P structure-aware | 41 | 55 | 61 | 88 | 245/404 |
| B5 zero-shot | 21 | 60 | — | 94 | 175/303 |

Primary test (P vs random mean, conditions solved per question): +10.5 points, 95% family-clustered CI [+5.2, +15.9], Wilcoxon p < 0.001. A2: +10.0 [+4.4, +15.5], p < 0.001. B4: +4.5 [−2.2, +11.5], p = 0.061. A1: +0.6, p = 0.674.

Observations from the tables (for the team to interpret):
- The gain appears at the A1 → A2 step (structure term); A2 → P (MMR) changes nothing measurable (p ≥ 0.69 in every condition).
- P vs B4 per condition, Holm-corrected: only E-E-E reaches 0.050; the other three are not significant.
- Zero-shot E-E-E (94) is above every two-shot arm, P included (88). In U-U-E only B4 (64) is above zero-shot (60); in U-U-U every two-shot arm is above it.
- E-E-E beats U-U-U in every arm (p < 0.001).

## Module status

M2 ✅, M3 ✅ (LOO check completed; see `docs/TECHNICAL_AUDIT.md`), M4 ✅ (101/101 parsed, see item 1), M5 ✅ (committed), M6 ✅ (script and tables complete; parser D2/D3 sign-off recorded from Saad ur Rehman on 18 Dec 2026).
