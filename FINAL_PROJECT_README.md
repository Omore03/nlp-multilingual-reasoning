# Final project handoff and plan: Urdu–English demonstration selection

**Group 30 · NLP Fall 2026 · Last updated 18 December 2026**
**Final deadline: Saturday 19 December 2026, 11:55 PM** (Google Drive link submission)

This document is for anyone who takes over the project, and for any LLM assistant they use. It covers what has been done, where everything lives, what is still missing, and a module-by-module plan to finish. **Read sections 1, 2 and 9 before changing anything.**

---

## 0. At a glance

> **Current status (18 Dec 2026): see [docs/FINAL_STATUS.md](docs/FINAL_STATUS.md).** All technical modules are complete
> and audited ([docs/TECHNICAL_AUDIT.md](docs/TECHNICAL_AUDIT.md)). What remains is human-only: the report and slide text,
> the video, sign-offs, the GitHub push and merge, and the Drive submission. Sections below record the plan as written on 16–17 Dec.

| | Status |
|---|---|
| Baseline pipeline (prompts, inference, resume, parser, metrics) | ✅ Done |
| GSM8K pilot: 10 questions, Gemma 4 31B / Gemma 3 4B / Gemma 3 1B | ✅ Done (intermediate report) |
| MultiMWP dataset: 240 demonstrations, 101 development questions | ✅ Done (Hussain) |
| MultiMWP v2: 162 text corrections | ✅ Approved by Hussain, 16 Dec; tests pass |
| Baselines B1–B5 on 101 questions | ✅ Run by Rayyan, audited 18 Dec |
| Proposed selector P and ablations A1, A2 | ✅ Implemented and run by Rayyan, audited 18 Dec |
| Results: P vs baselines | ✅ P +10.5 points vs random mean, CI [+5.2, +15.9]; zero-shot E-E-E higher than P |
| Error analysis (M7) | ✅ AI-assisted, 80 items (`reports/m7/`) |
| One clean branch with code and README | ✅ `final-project-integration`; ⏳ push and merge to `main` |
| Report, slides, video, Drive folder | 🟨 skeletons and figures ready; text and recording are the group's |


---

## 1. Rules that must not be broken

1. **The report must not be AI-written.** The course says AI-generated report content gets **zero for the whole final deliverable**. LLMs may help with code, analysis scripts, tables and figures produced from our data, and this planning document. **LLMs must not draft report or slide prose.** Do not reuse wording from Rayyan's MultiMWP note ("prepared with Claude") or from AI-assisted parts of the intermediate report.
2. **Never edit frozen data.** `data/processed/multimwp_v1/`, `data/processed/demo_pool.jsonl`, `data/processed/dev.jsonl` and everything under `results/` that already exists are provenance for published numbers. Corrections go into `multimwp_v2` through `corrections.json` (section 4).
3. **New data or a new selector means a new run identity.** Use a new config, a new `selector_version` and a new `output_path`. Never `--resume` an old journal against changed inputs; the runner refuses this deliberately.
4. **No gold answers in selection.** Selectors receive only `{'id', 'question_ur'}` from the runner (`src/inference/contracts.py: selector_query`). Offline plan builders may also read `question_en` and model outputs, but **never `answer`**.
5. **Real demonstrations must have `verified: true`.** The loader refuses any other demonstration pool. Do not flip the flag by hand. Use the review command in M1.
6. **Do not tune on the numbers you report.** Selector settings (section 5.4) are fixed in this document before any run. If you change them after seeing dev results, say so in the report.
7. **No secrets in Git.** API keys live only in the ignored `.env` file. `.env.example` has placeholders.

---

## 2. Project summary

**Question:** in few-shot prompting (no fine-tuning), how do (a) the choice of solved examples and (b) the prompt language (Urdu or English) affect a model's maths word-problem accuracy?

**Language conditions** (target question / examples / instructions; U = Urdu, E = English): `U-U-U`, `U-U-E`, `U-E-E`, `E-E-E`. Two solved examples per prompt. Answers are scored by exact numeric match after parsing the `FINAL_ANSWER:` line.

**Team (contributions so far):**

| Member | Area |
|---|---|
| Ammar Anees | Repository, prompts, inference and resume, integration, provenance audit, report assembly |
| Hussain Baqar | Datasets (GSM8K pilot, MultiMWP v1, 101-question dev set), validation, review |
| Rayyan Hasib | Random and similarity selectors, encoder and cache, local Ollama runs (4B/1B), MultiMWP baseline note |
| Saad ur Rehman | Answer parser, metrics, reconciliation, summaries, evaluation plan; MultiMWP v2 corrections |

---

## 3. History and results so far

### 3.1 GSM8K pilot (intermediate report, 25 Nov)
10 GSM8K training questions, 18 approved examples. Every arm has 80 configurations: 10 questions × 2 selectors × 4 conditions.

| Model | Random (seed 42) | Similarity | Zero-shot |
|---|---|---|---|
| Gemma 4 31B (Google AI Studio) | 40/40 | 40/40 | no data: 0/30 responses (HTTP 503) |
| Gemma 3 4B (Ollama, Q4_K_M) | 31/40 | 33/40 | 23/30 |
| Gemma 3 1B (Ollama, Q4_K_M) | 7/40 | 9/40 | 7/30 |

No strategy difference was established; for example, 4B U-U-U similarity 9/10 vs random 6/10 gives p = 0.25. Parser v2.1 accepts `FINAL_ANSWER` without a colon and lets the last marker decide. It recovers 15 correct answers and loses none. **Saad's sign-off on the parser change (D2/D3) is still open; record it in M6.**

### 3.2 MultiMWP baseline, old 31-question dev set (Rayyan, 9 Dec)
Gemma 3 4B and 1B through Ollama: 8 runs, 1,178 scored responses. Correct out of 124 (31 questions × 4 conditions):

| Model | Random 42 / 43 / 44 | Similarity | Zero-shot (out of 93) |
|---|---|---|---|
| Gemma 3 4B | 116 / 115 / 105 | 105 | 90 |
| Gemma 3 1B | 45 / 51 / 44 | **57** | 45 |

1B per condition (out of 31):

| Condition | Random 42 / 43 / 44 | Similarity | Zero-shot |
|---|---|---|---|
| U-U-U | 7 / 5 / 4 | 6 | 6 |
| U-U-E | 10 / 11 / 8 | 11 | 13 |
| U-E-E | 7 / 11 / 9 | 14 | (= U-U-E) |
| E-E-E | 21 / 24 / 23 | 26 | 26 |

Findings:
- 4B is at the ceiling on MultiMWP, so it can only show harm.
- **1B is the informative model.**
- On 1B, similarity is above every random seed (57 vs 44–51) but not significant (p = 0.065).
- All-English beats all-Urdu on 1B by 20 questions to 0 (p < 0.001).
- Similarity retrieves examples that share **names and topics, not the calculation**. The Kamal/Sunil age question pulls other Kamal/Sunil questions. This motivates the proposed method.

⚠️ Rayyan's MultiMWP code is on his **unpushed** local branch `local/multimwp-gemma-baselines`: `src/selection/multimwp_adapter.py`, `scripts/freeze_multimwp_selection.py`, `scripts/multimwp_analysis.py`, 10 configs, 7 tests. **It must be pushed (M0).** His results used the old 31 questions and v1 text, so they cannot be compared directly with 101-question runs.

### 3.3 Things checked and ruled out
- **Gemma 3 1B is not available on the Google AI Studio API** (checked 16 Dec): the key can only reach `gemma-4-31b-it` and `gemma-4-26b-a4b-it`. 1B runs must go through **Ollama on a local machine** (Rayyan's Mac). The cloud session's `.env` holds a Google key; it is not in Git.
- MultiMWP has almost no clean multi-step questions left. Of the 296 screened rows, 178 were rejected in Hussain's review; the rest of the "Simple" file is one-step. The "Algebraic" file has no answer key and many questions ask for two numbers. So the dev set was grown with newly written questions (section 4.2).

---

## 4. Datasets: current state, including today's updates

### 4.1 Timeline
| Date | Change | Where |
|---|---|---|
| 25 Nov | GSM8K pilot: 18 examples, 10 dev questions | `data/processed/` |
| 4 Dec | MultiMWP v1: 87 multi-step examples, 31 dev questions | `data/processed/multimwp_v1/` |
| 5 Dec | Pool grown to 240 (+153 one-step: 40 +, 40 −, 36 ×, 37 ÷) | same |
| **16 Dec** | **Dev grown to 101** (+70 newly written questions; old 31 archived byte-for-byte as `dev_31_archive.jsonl`) | same; Hussain's commits `19bab94` and `1997a54` (explicit review statuses) |
| **16 Dec** | **MultiMWP v2: 162 text corrections on 136 items** | `data/processed/multimwp_v2/` (this branch) |

### 4.2 The 70 new dev questions (Hussain, 16 Dec)
- 14 story templates × 5 numeric variants each. Each row stores `family`, `answer_expression` and `parameters`.
- All 70 answers were re-checked against their formulas and agree. English and Urdu contain the same numbers. None is a near-copy of an example question (highest word overlap 0.38).
- **7 of the 14 templates are `a*b-c`**, so 35 of the 70 questions test the same calculation. **Analyse by template family**: variants are not independent.

### 4.3 MultiMWP v2 (corrected text)
All 271 earlier items (240 examples + 31 dev) were read in both languages, plus one question per new template. Question text and review fields change; IDs, answers, worked solutions and families do not.

| Kind | Count | Examples |
|---|---|---|
| Meaning changed in Urdu | 20 | `2831`: "12 tables left" became "12 tables remain" (answer 96, not 256). `0788`: giver and receiver reversed. `2533`, `2817`, `2274`, `1822`: "each" dropped. `2349`: کل used for both "yesterday" and "total". `1123`: unreadable Urdu |
| Mistranslation | 54 | cobbler → موچی (shoemaker); treat → علاج (medical); Billy → بلی (cat); marbles → سنگ مرمر; puzzle → پہیلی (riddle); "lent" → دیں (gave) in the library template |
| Inconsistent names or objects | 32 | کمل/کمال, ایلیس/ایلس, موزے/جرابیں, ڈائمز/پیسے |
| Grammar and typos | 56 | "bargin", "Hoe much", "shopping card", garbled questions |
| Spacing only | 28 | `Mike 's age , is 11 .` → `Mike's age, is 11.` |

Files: `corrections.json` (edit this), `changes.csv` (old and new text for every edit), `demo_pool.jsonl`, `dev.jsonl`, `manifest.json`, `README.md`. Build: `python scripts/build_multimwp_v2.py`. Tests: `tests/test_multimwp_v2.py` (9 pass).

**Review gate:** Hussain approved all 162 corrections on 16 Dec 2026, recorded in `data/processed/multimwp_v2/review.json`. The rebuilt pool has 240 verified demonstrations and 101 verified development questions; the manifest has zero pending corrections. A fresh build and direct invariants passed. The dedicated pytest file still needs to be run in an environment with pytest installed (M1).

**Use v2 for all final-project runs.** If v2 cannot be approved in time, fall back to v1 and say so in the report.

---

## 5. Proposed method: structure-aware selection (methods 1 + 2 + 4)

### 5.1 Why
The current similarity selector embeds the raw Urdu question and picks the two nearest examples. In our data this fails in three measurable ways:
1. **It matches wording, not maths.** Names (Kamal, Sunil) and topics dominate the embedding.
2. **It ignores how many steps a problem needs.** The dev questions are multi-step, but 64% of the pool is one-step.
3. **It can pick two near-identical examples**, wasting one of the two slots.

### 5.2 The three components
| # | Component | What it does |
|---|---|---|
| **1** | **Structure matching** | Prefer examples whose worked solution uses the **same mix of operations** (+ − × ÷) and the same number of steps as the target question |
| **2** | **Masked similarity** | Compute text similarity after replacing names and numbers with placeholders, so stories with the same shape match regardless of who is in them |
| **4** | **Diversity (MMR)** | Pick the second example to be relevant but different from the first |

### 5.3 How each part is computed
**Example side (exact, offline).** From each pool item's `reasoning_en`, extract every `a op b = c` step. That gives the operation multiset, for example `{*, -}`, and the step count. The pool's worked solutions are generated from MultiMWP equations, so this is exact. Store it in the frozen plan.

**Question side (estimated, offline; the gold answer is never read).** Use the model's own draft solution:
- Source: the **zero-shot E-E-E response of the same model (Gemma 3 1B)**. Baseline module M5 produces it anyway, so it costs no extra calls. English drafts parse most reliably, and 1B scores 84% zero-shot in E-E-E.
- Extract the `a op b = c` steps from the draft to get the operation multiset and step count.
- **Fallback** if no steps can be parsed: step count = (count of numbers in the question − 1), operation types unknown. Use only the step-count term.

**Masked text.** Take `question_en` and replace numbers with `N`. Replace names with `PERSON`; names are capitalised words that are not sentence-initial, plus the project's name list (Kamal, Nimal, Sunil, ...). Embed with the same pinned encoder (`paraphrase-multilingual-mpnet-base-v2`, revision `4328cf26`). English is used because Urdu name detection is not available and the Urdu text is noisier. Ablation A2b checks an Urdu version with only numbers masked.

**Score for pool item d against question q:**
```
struct(q,d) = 0.6 * F1(ops_q, ops_d) + 0.4 * (1 - |n_q - n_d| / max(n_q, n_d))
              # F1 over operation multisets; n = step count; struct = 1.0 for an exact match
sim(q,d)    = cosine(masked_emb(q), masked_emb(d))
score(q,d)  = 1.0 * struct(q,d) + 0.5 * sim(q,d)
```
**Selection with diversity (MMR):**
```
d1 = argmax_d score(q,d)
d2 = argmax_{d != d1} [ score(q,d) - 0.5 * cosine(masked_emb(d), masked_emb(d1)) ]
```
Ties are broken by the smaller ID, so the selection is deterministic. The same two examples are used for all four conditions, which matches the baseline contract.

### 5.4 Fixed settings (do not tune on dev)
Weights 0.6 / 0.4 inside `struct`; 1.0 / 0.5 in `score`; MMR penalty 0.5; k = 2. These are set **before** any run. If time allows a sanity check, tune only by leave-one-out on the **pool** (each multi-step pool item as a query, measuring structure agreement), never on dev accuracy.

### 5.5 Known limit: pool coverage
Measured on v1, the operation mix of the 101 dev questions against the pool:
- **83 / 101** dev questions have at least 2 pool examples with exactly the same operation mix.
- **41 dev questions are "multiply then subtract", but only 5 pool examples are.** Those 5 will be reused heavily.
- **15 dev questions have no exact match** (mixes `*+-`, `*--`, `++-`, `*++`, `+++`). For these, the partial-match terms decide.

**Report results for three groups: exact match available, partial match only, and the 70 new vs the 31 old questions.**

### 5.6 How it plugs into the pipeline
The runner passes only `{'id', 'question_ur'}` to a selector, so the method follows the **frozen-plan pattern** already used by `src/selection/pilot_adapter.py`:
1. `scripts/freeze_structure_selection.py` (new): reads the pool, dev questions, the 1B zero-shot E-E-E journal and the encoder, then writes `data/selection/multimwp_v2_structure_plan.json`. The plan holds, per question: chosen IDs, draft-parse result, struct and sim scores, and hashes of all inputs.
2. `src/selection/structure_adapter.py` (new): `select_examples(query, pool, k, strategy, seed)` returns the frozen IDs after checking the pool hash and the Urdu question hash (copy the checks in `pilot_adapter.py`). It exposes `provenance()`.
3. Config `configs/multimwp_v2_gemma3_1b_structure.yaml` with `strategies: [structure]`, a new `selector_version`, and a new `output_path`.
4. Prompts are unchanged (`src/prompting/templates.py`, exactly 2 examples).

### 5.7 Expected improvement (honest estimate, not a guarantee)
No selection method is guaranteed to improve accuracy. The estimate below comes from our own 1B numbers on the old 31 questions:
- Random seeds pooled over conditions: **35–41%**.
- Raw similarity: **46%**.
- The similarity gain over random was concentrated where examples were in English: U-E-E +7 and E-E-E +5 of 31.

| Scenario | Proposed vs mean of random seeds (1B, pooled) | Where |
|---|---|---|
| Pessimistic | 0 to +3 points | If the draft-based operation estimate is often wrong in 1B's drafts, or the 5 heavily reused `*-` examples hurt |
| **Expected** | **+5 to +10 points** | Mostly U-E-E and E-E-E. Raw similarity already showed about +10 there; structure matching targets the documented failure |
| Optimistic | +12 to +15 points in U-E-E / E-E-E | If structure is the main driver |
| U-U-U | about 0 to +3 points | 1B mostly fails to understand the Urdu question, so selection cannot fix that |

**What we can detect with 101 questions.** For one condition, a net gain of about 10 questions (for example 15 fixed, 5 broken) reaches p ≈ 0.04 with McNemar. Smaller gains need the pooled per-question test (section 6.3), which can detect about +5 points. **If the method does not beat random, report that honestly**; similarity-based selection also failed to beat random reliably in our earlier runs.

---

## 6. Experiment plan

### 6.1 Arms (Gemma 3 1B, Ollama, MultiMWP v2, 101 dev questions, k = 2)
| Arm | Strategy | Conditions | Calls |
|---|---|---|---|
| B1–B3 | Random, seeds 42 / 43 / 44 | 4 | 1,212 |
| B4 | Raw Urdu similarity (Rayyan's selector, new plan on v2) | 4 | 404 |
| B5 | Zero-shot (also supplies the drafts for the proposed method) | U-U-U, U-U-E, E-E-E | 303 |
| **P** | **Structure-aware (1 + 2 + 4)** | 4 | 404 |
| A1 | Masked similarity only (method 2) | 4 | 404 |
| A2 | Structure + masked similarity, no MMR (1 + 2) | 4 | 404 |
| A2b *(optional)* | As P, but with the Urdu numbers-masked embedding | 4 | 404 |

That is about 3,100 calls without A2b. Rayyan's 1B runs had a median of about 114 output tokens, so this is a few hours on his Mac. **Run B5 first**, because P needs its drafts.

Decoding is identical to Rayyan's runs: temperature 0, top-p 1, seed 42, `max_tokens` 2048, `num_ctx` 4096, model digest `97558784...`.

### 6.2 Optional: 4B as a ceiling check
Run B1 and P only, on 4B. Report it as "no room to improve" context, not as evidence.

### 6.3 Analysis (fixed in advance)
- **Primary test:** P vs the mean of random seeds B1–B3. For each question, take the number of conditions solved (0–4), then use a Wilcoxon signed-rank test on the 101 per-question differences. Add a **family-clustered bootstrap** 95% CI (14 new templates, plus the old 31 questions treated as their own clusters).
- **Secondary:** McNemar per condition for P vs B4 and P vs each random seed, with Holm correction across the 4 conditions.
- **Breakdowns:** exact-match vs partial-match questions (section 5.5), new 70 vs old 31, draft parsed vs fallback.
- **Ablations:** B4 → A1 → A2 → P shows the contribution of each component.
- **Error tags:** a sample of P's failures labelled as copied-wrong-operation, arithmetic slip, misread Urdu, or cut-off/loop.

---

## 7. Work modules

Status key: ⬜ not started · 🟨 in progress · ✅ done. Owners are suggestions; the team decides.

### M0. Repository consolidation · owner: Ammar · ✅ (push/merge pending; see docs/FINAL_STATUS.md)
- Push Rayyan's `local/multimwp-gemma-baselines` and this branch (`multimwp-v2-quality`).
- Merge into one final branch, then `main`.
- Update the root `README.md` (course requirement) with setup, how to reproduce each table, and a link to this file.
- **Done when:** `main` contains all code, data, configs and results used in the report; `python -m pytest -q` passes on a clean clone; the GitHub link is in the report.

### M1. Finalise MultiMWP v2 · owner: Hussain / Saad · ✅
- Review recorded: all 162 corrections approved by Hussain Baqar on 16 Dec 2026; `manifest.json` shows zero pending corrections and names the reviewer.
- Rebuild check and direct data invariants passed. Run `python -m pytest -q tests/test_multimwp_v2.py` in an environment with pytest installed to complete the test gate.

### M2. Baseline selection plans on v2 · owner: Rayyan · ✅ · needs M1
- Embed all 341 v2 Urdu questions (240 + 101) with the pinned encoder.
- Freeze random (seeds 42/43/44) and similarity plans for v2, using his `freeze_multimwp_selection.py` pointed at `multimwp_v2`.
- **Done when:** the plans are committed with encoder and cache hashes, and re-freezing gives identical files.

### M3. Proposed selector · owner: Rayyan + Saad (an LLM may write this code) · ✅ · needs M1
- `src/selection/structure.py`: operation extraction (`a op b = c` regex, ×/x/÷ normalised), masking, the `struct`/`sim`/`score` functions and MMR exactly as in section 5.3.
- `scripts/freeze_structure_selection.py`, `src/selection/structure_adapter.py` (section 5.6), configs for P, A1, A2 (and A2b).
- Tests:
  - operation extraction on pool solutions matches the MultiMWP equations;
  - masking removes all numbers and names in a fixture;
  - selection is deterministic;
  - the adapter refuses a changed pool or question;
  - **no access to `answer`** (pass a pool or query with answers removed and expect identical output).
- **Done when:** tests pass, and the plan for all 101 questions is frozen after B5 finishes.

### M4. Draft extraction · owner: Saad · ✅ · needs B5
- From the B5 E-E-E journal, parse each response's operations; record parsed or fallback per question.
- **Done when:** a coverage table exists (target: at least 80% parsed); it feeds M3's freeze step.

- Status (17 Dec): plans frozen, selector + tests, 101/101 drafts parsed, all 8 arms run with 0 failures; details and caveats in `docs/multimwp_v2_run_status.md`. Journals committed on 18 Dec (`.gitignore` exception added); M6 needs the parser D2/D3 sign-off.

### M5. Runs · owner: Rayyan (Mac, Ollama 0.40.18, `gemma3:1b`) · ✅ (journals committed 18 Dec) · needs M2, then M3
- Order: **B5 → B1–B4 → (freeze P/A1/A2) → P → A1 → A2.**
- One config and one output folder per arm; `--resume` only within an arm.
- **Done when:** every journal is reconciled (`complete: true`, no missing configurations) and committed with its manifest.

### M6. Evaluation and statistics · owner: Saad · ✅ (parser D2/D3 sign-off pending) · needs M5
- Score all arms with parser v2.1, then run the section 6.3 analysis.
- Produce the report tables and one figure (accuracy by condition and arm) with a script, committed alongside.
- Record the parser D2/D3 sign-off.
- **Done when:** `scripts/final_analysis.py` regenerates every number in the report from committed files.

### M7. Error analysis · owner: Hussain + Saad · ✅ AI-assisted (`reports/m7/`); not human-verified · needs M5
- Tag 30–40 P failures and 30–40 B4 failures with the section 6.3 categories.
- **Done when:** a small table of error counts exists for the report.

### M8. Report (IEEE double-column, ≤ 5 pages including references) · owner: all, assembled by Ammar · 🟨 skeleton in `report_final/` · needs M6
- **Written by the team, not by an LLM.**
- Required sections: Abstract, Introduction, Methodology, Results and Discussion, Conclusion, References.
- **Methodology is mostly the proposed selector** (section 5). Cite baselines briefly rather than re-explaining them:
  - similarity retrieval: Liu et al. 2022, "What Makes Good In-Context Examples for GPT-3?";
  - complexity-based prompting: Fu et al. 2023;
  - MMR: Carbonell & Goldstein 1998;
  - the dataset: Gamage et al. 2025, MultiMWP, DOI 10.1109/TASLPRO.2025.3552936.

  Check every citation yourselves.
- Include the GitHub link.
- **Done when:** the PDF is under 5 pages, every number matches M6's output, and every member has read it.

### M9. Slides (≤ 10) · owner: all · 🟨 skeleton in `slides_final/` · needs M6
- Suggested slides: Introduction · Literature Review · Methodology (2 slides) · Results (2–3) · Conclusion. Every member presents at least one section.
- Export as `Group30_Presentation_Slides.pdf`.

### M10. Video (≤ 10 minutes) · owner: all · ⬜ · needs M9
- Zoom recording of the slides with **all members speaking** → `Group30_Video_Presentation.mp4`.

### M11. Submission · owner: Ammar · ⬜ · needs M0, M8, M9, M10
Upload this structure to Drive:
```
Group30_NLP-Project_Fall26/
├── Group30_Presentation_Slides.pdf
├── Group30_Report.pdf
├── Group30_Video_Presentation.mp4
└── Group30_ImplementedCode/      (a copy of the final repo, without .env or model weights)
```
Share the link (anyone with the link can view) and submit **before 19 Dec, 11:55 PM**. Confirm the group number (30, taken from Rayyan's report) before naming the files.

---

## 8. Timeline

| When | Modules |
|---|---|
| Wed 16 Dec (tonight) | M0 (push branches), M1 (record review), start M3 code |
| Thu 17 Dec | M2, M5 B5 then B1–B4; finish M3 and M4; freeze P/A1/A2 |
| Fri 18 Dec | M5 P/A1/A2; M6; M7; start M8 and M9 |
| Sat 19 Dec | Finish M8 and M9; record M10; M11 before 11:55 PM |

If time runs short, cut in this order: A2b, then 4B ceiling, then A2, then M7. **Never cut B1–B3, B4, B5 or P.**

---

## 9. Instructions for a new maintainer or LLM assistant

**Branch map (as of 16 Dec):**
| Branch | Contents |
|---|---|
| `main` | First real pilot only (commit `01f5247`); out of date |
| `intermediate-stage` | Intermediate baseline: 380 scored configs, parser v2.1, Ollama backend, analysis scripts, IEEE intermediate report |
| `Hussain` | `intermediate-stage` + MultiMWP v1 (240 examples / 101 dev) |
| `multimwp-v2-quality` | `Hussain` + MultiMWP v2 corrections, review tooling, this document |
| `local/multimwp-gemma-baselines` | **Rayyan's laptop only:** MultiMWP adapter, freeze and analysis scripts, 31-question results |

**Setup:**
```bash
python3.12 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements.txt            # requirements-encoder.txt only for new embeddings
python -m pytest -q
```

**Key files:**
- `src/inference/runner.py` — run, preview, resume; refuses changed inputs.
- `src/inference/contracts.py` — data loader and selector boundary.
- `src/prompting/templates.py` — the four language templates (2 examples).
- `src/selection/select.py` — `select_examples(query, pool, k, strategy, seed)` contract.
- `src/selection/pilot_adapter.py` — the frozen-plan pattern to copy for the new selector.
- `src/evaluation/` — parser v2.1, metrics, report.
- `scripts/build_multimwp_v2.py` — dataset v2 build and review.
- `configs/pilot_ollama_gemma3_1b.yaml` — template for 1B Ollama configs.

**Working rules for an LLM:**
1. Read section 1 first. Do not write report or slide prose.
2. Before changing data, read `data/processed/multimwp_v2/README.md`; change only `corrections.json`, then rebuild.
3. Before running, check the config points at v2, has a new `output_path` and a new `selector_version`.
4. Treat everything in `results/` and every `*_archive.jsonl` as read-only.
5. After each module, update its status line in section 7 and commit.
6. Report numbers exactly as produced by scripts. Never round toward the hoped-for result, and never drop an arm because it looks bad.
7. Gemma 3 1B is **not** on the Google API. Use Ollama locally. If no local machine is available, say so rather than switching models silently.

**Open questions:**
- Who reviewed the v2 corrections, and were all accepted? (M1)
- Group number confirmation (30?). (M11)
- Rayyan's branch push. (M0)
- Parser D2/D3 sign-off. (M6)
