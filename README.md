# Urdu–English mathematical reasoning: structure-aware demonstration selection

CS5316 NLP Theory and Application, Fall 2026 · **Group 30** · Muhammad Ammar Anees, Hussain Baqar, Rayyan Hasib, Saad ur Rehman

We study how the choice of two worked examples (demonstrations) and the prompt language affect few-shot math
word-problem solving in Urdu and English. The model's weights are never changed: this is in-context learning only.
Our proposed method, **structure-aware selection (P)**, picks demonstrations whose arithmetic structure matches the
target question. It combines that with masked-English semantic similarity and MMR diversity.

> Status and remaining human-only tasks: [docs/FINAL_STATUS.md](docs/FINAL_STATUS.md).
> Full design and handoff history: [FINAL_PROJECT_README.md](FINAL_PROJECT_README.md).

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

## Repository layout

| Path | Contents |
|---|---|
| `data/processed/multimwp_v2/` | Final dataset: 240-item demo pool, 101 dev questions, 162 approved corrections, manifest |
| `data/processed/multimwp_v1/`, `data/processed/*.jsonl` | Frozen earlier datasets: MultiMWP v1 and the GSM8K pilot |
| `data/selection/` | Frozen selection plans (hashed) and pinned-encoder embedding caches (`.npz`) |
| `src/selection/structure.py` | Proposed selector: operation extraction, masking, scoring, MMR |
| `src/inference/runner.py` | Resumable runner with run identities and manifest checks (Ollama / Google backends) |
| `src/evaluation/` | Parser v2.1, metrics, reconciliation |
| `configs/multimwp_v2_*.yaml` | One config per final arm |
| `results/multimwp_v2_gemma3_1b*/` | Raw journals, evaluated responses, manifests and reconciliation receipts for all 8 arms |
| `scripts/final_analysis.py` | Predetermined analysis → `reports/final/` |
| `scripts/audit_final.py` | Independent audit of the dataset and all 3,131 responses → `reports/final/audit.json` |
| `scripts/supplementary_stats.py` | Post-hoc robustness checks → `reports/final/supplementary.*` |
| `scripts/m7_*.py`, `reports/m7/` | Error analysis: sampling, annotations, tables |
| `scripts/make_figures.py`, `reports/figures/` | All figures (SVG, PDF, PNG) |
| `report_final/` | IEEE report skeleton, generated tables, bibliography, fact sheet (the text is written by the group) |
| `slides_final/` | Editable slide skeleton and timing plan |
| `docs/` | Audit, experiment inventory, reproduction guide, status, historical notes |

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

## Reproduce everything offline (no model or API key needed)

```bash
python -m pytest -q
```

```bash
python scripts/final_analysis.py && python scripts/audit_final.py && python scripts/supplementary_stats.py
```

```bash
python scripts/make_figures.py && python scripts/make_report_tables.py && python scripts/make_slides.py
```

Details, expected hashes and the plan-refreeze check: [docs/REPRODUCE_FINAL.md](docs/REPRODUCE_FINAL.md).

## Re-running inference

Inference needs Ollama with `gemma3:1b` at digest `97558784bdc9…` (Q4_K_M). Each arm has one config. Never resume a
journal into a different config; write to a new output folder. Run order: B5 → B1–B4 → freeze P/A1/A2 → P, A1, A2.
Commands: [docs/REPRODUCE_FINAL.md](docs/REPRODUCE_FINAL.md#re-running-inference).

## Team contributions

The team should confirm this table before submission.

| Member | Contribution |
|---|---|
| Muhammad Ammar Anees | Project lead; repository and model setup, bilingual prompts, inference/resume runner, provenance audit; final integration and audit (AI-assisted, 18 Dec) |
| Hussain Baqar | GSM8K bilingual pilot data; MultiMWP pool screening and promotion; 70 authored dev questions (14 families); review and approval of the 162 v2 corrections |
| Rayyan Hasib | Random/similarity selectors and pinned encoder; Ollama backend; proposed selector implementation, frozen plans, all eight final runs, final analysis script |
| Saad ur Rehman | Numerical parser, metrics, reconciliation and evaluation plan; MultiMWP v2 corrections and build/review tooling; final-project module plan |

AI assistance (Claude Code) was used for code, audits, data tooling, figures and documentation, as the course
allows. It was **not** used to write report or slide prose.

## Earlier stages

- 25 Nov intermediate (GSM8K pilot, 10 questions): [reports/baseline_2026_11_25/baseline_report.pdf](reports/baseline_2026_11_25/baseline_report.pdf),
  [BASELINE_COMPLETION_REPORT.md](BASELINE_COMPLETION_REPORT.md), [REPRODUCE_BASELINE.md](REPRODUCE_BASELINE.md),
  and the `intermediate-stage` branch.
- 9 Dec MultiMWP v1 baseline (31 dev questions, 1B and 4B): `results/multimwp_gemma3_*`, `reports/multimwp_full/`.

## Licences

MultiMWP: CC BY 4.0 (Gamage et al., 2025, DOI 10.1109/TASLPRO.2025.3552936). GSM8K: MIT. See `docs/dataset_sources.md`.
