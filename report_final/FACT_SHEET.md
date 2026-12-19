# Report fact sheet (verified numbers and facts, not report text)

The course forbids AI-generated report prose. This file lists **facts only**, as terse bullets with their source
files, so the group can write each section in their own words. Do not paste these bullets into the report as they are.

Every number comes from `reports/final/numbers.json` (predetermined analysis), `reports/final/supplementary.json`
(post-hoc, must be labelled as such), `reports/final/audit.json`, or `reports/m7/summary.json`.

## Required sections and what each must cover (course: Abstract, Introduction, Methodology, Results and Discussion, Conclusion, References; ≤ 5 pages, IEEE double column)

| Section | Must explain | Budget |
|---|---|---|
| Abstract | task; method in one line; data and model; headline effect with CI; zero-shot E-E-E caveat | 150–200 words |
| Introduction | why Urdu math reasoning; why demonstration choice matters; research question; contribution; related work (CoT, MGSM, example retrieval, diversity/MMR, complexity prompting) | ~0.6 page |
| Methodology | data and v2 corrections; four language conditions; baselines; three components of P with formulas and fixed weights; where the structure estimate comes from; arms table; model and decoding; parser; statistics | ~1.5 pages |
| Results and Discussion | accuracy table; primary test; per-condition McNemar; ablation; zero-shot comparison; language effect; error analysis; limitations | ~2 pages |
| Conclusion | answer to the research question; main limitation; future work | ~0.3 page |
| References | from `references.bib` (verify each) | ~0.4 page |

## Data
- Pool: 240 verified bilingual demonstrations (153 single-step, 87 multi-step), MultiMWP Simple split, CC BY 4.0.
- Dev: 101 questions = 31 original MultiMWP + 70 newly authored (14 template families × 5 numeric variants, Hussain).
- v2 = v1 with 162 text corrections (meaning, grammar, spacing), all approved by Hussain Baqar on 16 Dec 2026; answers unchanged; numbers agree EN/UR for every item.
- Audit: no duplicate IDs, pool/dev disjoint, 0 identical masked-text collisions between pool and dev, every authored answer recomputes from its expression, every original question matches its source equation.

## Setup
- Model: Gemma 3 1B instruct, Ollama `gemma3:1b`, Q4_K_M, digest 97558784…; temperature 0, top-p 1, seed 42, max 2048 output tokens, context 4096.
- Conditions (question–examples–instructions): U-U-U, U-U-E, U-E-E, E-E-E. Two demonstrations per few-shot prompt; same two demos for a question across all four conditions.
- Arms: B1–B3 random (selection seeds 42/43/44), B4 Urdu semantic similarity, B5 zero-shot, A1 masked English similarity, A2 structure + masked similarity (no MMR), P structure + masked similarity + MMR.
- Responses: 404 per two-shot arm, 303 zero-shot; 3,131 total; 0 failed calls; all prompts rebuild byte-for-byte from the templates.
- P settings fixed before runs: struct = 0.6·F1(ops) + 0.4·step agreement; score = 1.0·struct + 0.5·cosine (masked English, MPNet rev 4328cf26); second pick MMR penalty 0.5; ties → smaller ID.
- Structure of the dev question comes from the 1B model's own zero-shot E-E-E answer (B5); 101/101 parsed after the parser was widened for formatting (LaTeX, markdown) before any proposed arm ran.
- Statistics (predetermined): exact Wilcoxon signed-rank on per-question conditions solved (0–4), arm vs mean of B1–B3; family-clustered bootstrap CI (10,000 resamples, 45 clusters); exact McNemar per condition with Holm over 4 conditions.

## Results (predetermined)
- Accuracy (correct/404): B1 213, B2 206, B3 189 (mean 202.7 = 50.2%), B4 221 (54.7%), A1 205 (50.7%), A2 243 (60.1%), P 245 (60.6%); B5 175/303 (57.8%).
- P per condition (/101): U-U-U 41, U-U-E 55, U-E-E 61, E-E-E 88. B5: U-U-U 21, U-U-E 60, E-E-E 94.
- Primary: P +10.5 points vs random mean, 95% CI [+5.2, +15.9], Wilcoxon p = 2.1×10⁻⁵ (82 non-zero). A2 +10.0 [+4.4, +15.5], p < 0.001. B4 +4.5 [−2.2, +11.5], p = 0.061. A1 +0.6 [−6.4, +7.7], p = 0.674.
- P vs B4 per condition (Holm): only E-E-E reaches 0.050 (21/7); others 0.36.
- Ablation: A1 → A2 E-E-E 26/6, p < 0.001 (the structure term); A2 → P no condition differs (p ≥ 0.69); B4 → A1 none significant.
- Language: E-E-E beats U-U-U in every arm (p < 0.001).
- Zero-shot E-E-E (94) is higher than every two-shot arm including P (88). Must be stated.

## Results (supplementary, post-hoc, label as such)
- Coarser clustering (old 31 grouped by source equation pattern, 31 clusters): P CI [+5.2, +15.8]; cluster-level sign-flip p = 0.029 (weaker than the question-level Wilcoxon).
- Subgroups: new70 P +11.8 [+5.2, +18.6]; old31 P +7.5 [−0.8, +16.4], p = 0.13 (not significant alone).
- P vs zero-shot on shared conditions: U-U-U 41 vs 21 (Holm p = 0.002); U-U-E 55 vs 60 (p = 0.51); E-E-E 88 vs 94 (p = 0.29); total 184 vs 175 of 303 (Wilcoxon p = 0.30).
- Random seeds span 5.9 points (189–213); P is 7.9 points above the best seed.
- Leave-one-out pool check: P picks a same-operation demo 98.9% of the time vs 34.7% masked similarity, 11.3% random.
- Demo reuse: P uses 52 distinct demos; one demo (2825) serves 37/101 questions; A2: 2690 serves 38.

## Confirmatory runs

- Dev P-ur used an Urdu draft and Urdu similarity. It scored 227/404 against 221/404 for Urdu similarity and 245/404 for P. P-ur versus Urdu similarity gained 1.5 points (95% CI −7.1 to +9.7, p = 0.472).
- Held-out P scored 151/240, random 137/240 and Urdu similarity 144/240. Zero-shot scored 101/180 across three conditions. P versus random gained 5.8 points (95% CI −1.6 to +12.9, p = 0.125).
- Full comparisons and condition counts are in [the confirmatory results](../reports/final/local_runs.md).

## Error analysis (M7)
- 80 failures: 10 per condition per arm, P and B4, fixed seed 20261219.
- Annotation: two independent AI reviewers + AI adjudication (Cohen's κ = 0.79 on primary; 12 adjudicated). The project owner reviewed and approved all 80 revised labels.
- Primary categories P / B4: wrong reasoning structure 22/19, Urdu comprehension 5/5, wrong operation 4/6, arithmetic 2/3, copied from example 1/3, truncation/repetition 1/1, multiple 3/2, other 2/1, extraction 0/0.
- Counts describe the composition of failures; P has fewer failures overall (159 vs 183 of 404), so the counts are not error rates.

## Limitations to state
1. P uses an extra model call (zero-shot English draft) and English information the Urdu baselines do not get.
2. A1 changes two things at once (masking and English instead of Urdu); the planned A2b Urdu masking arm was not run.
3. Design used the 101 dev questions. The follow-up held out 60 questions from the original demonstration pool, leaving 180 candidates.
4. One 1B model, one quantisation, greedy decoding.
5. 70 of 101 questions come from 14 templates; dependence handled by clustering, but effective sample size is small.
6. Draft parser widened after inspecting the drafts (formatting only, before P ran).
7. Selector concentrates on a few demos.
8. MultiMWP is public: possible training contamination for the original 31; the 70 authored questions are new.
9. Two runner versions (1.5.0, 1.6.0); prompts verified identical; 1.5.0 source recovered under `archive/runner_1.5.0/`; follow-up runs use 1.7.0.
10. The initial agreement statistic measures the two automated reviewers. One human reviewed the revised labels.
