# Urdu–English mathematical reasoning: structure-aware demonstration selection

CS5316 NLP Theory and Applications, Fall 2026 · **Group 30** · Muhammad Ammar Anees, Hussain Baqar, Rayyan Hasib, Saad ur Rehman

**Group 30 submission deadline (extended by the TA)** — Sunday, 20 December 2026 at 11:00 PM PKT.

We study how the choice of two worked examples (demonstrations) and the prompt language affect few-shot math
word-problem solving in Urdu and English. The model's weights are never changed: this is in-context learning only.
Our proposed method, **structure-aware selection (P)**, picks demonstrations whose arithmetic structure matches the
target question. It combines that with masked-English semantic similarity and MMR diversity.

[Method and evaluation](FINAL_PROJECT_README.md) · [Reproduce the results](docs/REPRODUCE_FINAL.md) · [Technical audit](docs/TECHNICAL_AUDIT.md) · [Earlier experiments](#earlier-stages)

## Project documents

| Document | Files |
|---|---|
| **Final report** | [Read the PDF](report_final/main.pdf) · [LaTeX source](report_final/main.tex) · [Overleaf ZIP](report_final/Group30_Overleaf.zip) · [Build instructions](docs/REPRODUCE_FINAL.md#report-build) |
| Supporting results | [Development tables](reports/final/tables.md) · [Urdu and held-out runs](reports/final/local_runs.md) · [Error analysis](reports/m7/tables.md) |
| Presentation resources | [Figures](reports/figures/) · [Results by condition](reports/final/tables.md) · [Suggested timing and speakers](slides_final/TIMING.md) |
| Earlier milestone | [Intermediate report](reports/intermediate/intermediate_report.pdf) |

## Final results (Gemma 3 1B, MultiMWP v2, 101 dev questions)

| Arm | U-U-U | U-U-E | U-E-E | E-E-E | Total |
|---|---|---|---|---|---|
| B1–B3 random (seeds 42/43/44) | 34 / 22 / 26 | 51 / 53 / 46 | 52 / 57 / 51 | 76 / 74 / 66 | 213 / 206 / 189 of 404 |
| B4 Urdu semantic similarity | 32 | 64 | 51 | 74 | 221/404 |
| A1 masked English similarity | 30 | 57 | 52 | 66 | 205/404 |
| A2 structure + masked similarity | 41 | 54 | 62 | 86 | 243/404 |
| **P structure + masked sim. + MMR** | **41** | **55** | **61** | **88** | **245/404** |
| B5 zero-shot (no examples) | 21 | 60 | — | 94 | 175/303 |

Conditions are question–examples–instructions language (U = Urdu, E = English). The counts are out of 101 per
condition. Zero-shot has no examples, so U-E-E does not apply and its total is out of 303.

- **Primary test (fixed in advance):** P beats the mean of the random seeds by **+10.5 accuracy points**, with a
  95% family-clustered bootstrap CI of [+5.2, +15.9] and an exact Wilcoxon p = 2×10⁻⁵.
- **Where the gain comes from:** masked similarity alone adds +0.6 (p = 0.67). Adding the structure term
  (A1 → A2) produces the gain. MMR (A2 → P) adds nothing measurable.
- **Limits:** zero-shot E-E-E (94) is higher than every two-shot arm, P included (88). On the three conditions
  they share, P and zero-shot do not differ significantly (184 vs 175 of 303, p = 0.30). P beats zero-shot clearly
  only in U-U-U (41 vs 21).
- Supplementary post-hoc checks, the error analysis and all limitations:
  [reports/final/supplementary.md](reports/final/supplementary.md), [reports/m7/tables.md](reports/m7/tables.md),
  [report_final/FACT_SHEET.md](report_final/FACT_SHEET.md).

## Follow-up experiments

On the same 101 development questions, the Urdu-draft variant scored 227/404 versus 221/404 for Urdu similarity.
For the held-out evaluation, we reserved 60 questions from the demonstration pool and retrieved from the other 180.
P scored 151/240 versus 137/240 for random selection (seed 42). The 5.8-point gain was uncertain
(95% clustered interval from −1.6 to +12.9 points). See the [follow-up analysis](reports/final/local_runs.md)
and [run index](results/README.md).

## Repository layout

| Path | Contents |
|---|---|
| `data/processed/multimwp_v2/` | Final dataset: 240-item demo pool, 101 dev questions, 162 approved corrections, manifest |
| `data/processed/multimwp_v1/`, `data/processed/*.jsonl` | Frozen earlier datasets: MultiMWP v1 and the GSM8K pilot |
| `data/selection/` | Frozen selection plans (hashed) and pinned-encoder embedding caches (`.npz`) |
| `src/selection/structure.py` | Proposed selector: operation extraction, masking, scoring, MMR |
| `src/inference/runner.py` | Resumable runner with run identities and manifest checks (Ollama / Google backends) |
| `src/evaluation/` | Parser v2.1, metrics, reconciliation |
| `configs/multimwp_v2_*.yaml` | Seven primary and four follow-up configs. B1 and B4 share a run on each split |
| `results/multimwp_v2*/` | Raw journals, evaluated responses, manifests and reconciliation receipts for all 11 runs |
| `scripts/final_analysis.py` | Predetermined analysis → `reports/final/` |
| `scripts/audit_final.py` | Independent audit of the dataset and all 4,435 responses → `reports/final/audit.json` |
| `scripts/supplementary_stats.py` | Post-hoc robustness checks → `reports/final/supplementary.*` |
| `scripts/m7_*.py`, `reports/m7/` | Error analysis: sampling, annotations, tables |
| `scripts/make_figures.py`, `reports/figures/` | All figures (SVG, PDF, PNG) |
| `report_final/` | Final IEEE paper (PDF and LaTeX), generated tables, bibliography, fact sheet (the text is written by the group) |
| `slides_final/` | Suggested presentation timing and speaker assignments |
| `docs/` | Audit, data sources and reproduction guide |

## Install

Python 3.12 or 3.13, run from the repository root.

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
python -m pip install -r requirements.txt
```

For figures, statistics cross-checks and slides, also install `scipy matplotlib python-pptx`. You only need
`requirements-encoder.txt` to compute new embeddings: the committed caches are enough to re-freeze every plan.

## Verify the saved results offline

```bash
python -m pytest -q
```

```bash
python scripts/audit_final.py
```

The audit checks 4,435 responses across 11 runs. The eight primary arms account for 3,131 responses, P-ur adds 404 and the held-out evaluation adds 900. It rewrites the audit receipt. To regenerate scores, tables or figures, use a separate checkout to protect any edits.

Details, expected hashes and the plan-refreeze check: [docs/REPRODUCE_FINAL.md](docs/REPRODUCE_FINAL.md).

## Re-running inference

Inference needs Ollama with `gemma3:1b` at digest `97558784bdc9…` (Q4_K_M). See the [configuration index](configs/README.md) for shared runs and the [follow-up plan](docs/LOCAL_RUNS_PLAN.md) for the additional experiments. Never resume a
journal into a different config; write to a new output folder. Run order: B5 → B1–B4 → freeze P/A1/A2 → P, A1, A2.
Commands: [docs/REPRODUCE_FINAL.md](docs/REPRODUCE_FINAL.md#re-running-inference).

## Earlier stages

- GSM8K pilot, 10 questions — [report](reports/baseline_2026_11_25/baseline_report.pdf) and [audit evidence](evidence/baseline_2026_11_25/).
- MultiMWP v1, 31 questions — [comparison](reports/multimwp_full/report.pdf) and [zero-shot results](reports/multimwp_zeroshot/report.pdf).
- [Reproduce earlier experiments](REPRODUCE_BASELINE.md) · [Experiment archive](archive/README.md)

Use these studies for background. Their question sets differ from the final study. The [main development results](reports/final/tables.md) use seven MultiMWP v2 runs. The [follow-up analysis](reports/final/local_runs.md) covers Urdu retrieval and the held-out split. See the [run log](docs/multimwp_v2_run_status.md) for setup details.

## Licences

MultiMWP: CC BY 4.0 (Gamage et al., 2025, DOI 10.1109/TASLPRO.2025.3552936). GSM8K: MIT. See [dataset sources](docs/dataset_sources.md).
