# Reproducing the final results

All final numbers can be regenerated offline from committed files. You don't need the model, an API key or the
encoder weights. These steps were verified on 18 Dec 2026 (Linux, Python 3.13, pinned `requirements.txt` plus
scipy, matplotlib and python-pptx).

Use a clean checkout for regeneration. The analysis scripts rewrite generated files. To verify the published evidence without rebuilding the deliverables, run sections 1, 2 and 4. Earlier experiments have a [separate reproduction path](../REPRODUCE_BASELINE.md).

## 1. Environment

```bash
python3 -m venv .venv && source .venv/bin/activate
```

```bash
python -m pip install -r requirements.txt scipy matplotlib python-pptx
```

## 2. Tests

```bash
python scripts/build_multimwp_v2.py --check
python -m pytest -q
```

Expected: 323 passed (Rayyan's 319 plus 4 integration regression tests).

## 3. Predetermined analysis (rescoring all journals)

```bash
python scripts/final_analysis.py
```

This rescores every journal with parser v2.1 and rewrites `results/multimwp_v2_*/pilot_evaluated.jsonl`,
`pilot_summary.*`, `pilot_reconciliation.json` and `reports/final/{numbers.json,tables.md,per_question.csv,accuracy_by_condition.svg}`.
On 18 Dec every one of these files was regenerated **byte-identical** to Rayyan's originals. Check with:

```bash
git status --short results reports/final
```

## 4. Independent audit

```bash
python scripts/audit_final.py
```

The script exits 0 and prints `"passed": true` with 4,435 records (3,131 primary, 404 P-ur and 900 held-out). It checks the following:

- **Dataset:** counts, IDs, disjointness, review metadata, arithmetic, EN/UR number agreement, the 162 approved corrections.
- **Runs:** for each arm, coverage, duplicates, status, model digest, decoding settings, data fingerprints, selection seed and run identity.
- **Prompts and demonstrations:** every prompt is rebuilt byte-for-byte from the templates; the demonstrations match the frozen plan and its hash, and are the same across conditions.
- **Scores:** independent rescoring agrees with `pilot_evaluated.jsonl` and `numbers.json`.

## 5. Selection plans are deterministic

```bash
python scripts/freeze_multimwp_selection.py --dataset multimwp_v2 && git diff --stat data/selection
```

```bash
python scripts/freeze_structure_selection.py && git diff --stat data/selection
```

- **Baseline plan:** re-freezing gives a byte-identical file (sha256 `4e96ba91…`).
- **Structure plan:** every selected demonstration pair, and the coverage block, is identical. The logged
  `score`/`sim` values differ only in the 6th decimal (23 values, at most 1×10⁻⁶) between macOS, where the plan was
  frozen, and Linux, because of floating-point differences between the two platforms. The runs pin the committed
  plan (`0a449736…`). If you started with a clean checkout and only generated these score differences, restore the committed plan after checking the diff:

```bash
git restore --worktree -- data/selection/multimwp_v2_structure_plan.json
```

## 6. Supplementary statistics, error analysis, figures and tables

```bash
python scripts/supplementary_stats.py
```

```bash
python scripts/m7_sample_failures.py && python scripts/m7_build_annotations.py
```

```bash
python scripts/make_figures.py && python scripts/make_report_tables.py
```

- The M7 sample is deterministic (seed 20261219). The annotation files in `reports/m7/reviews/` come from
  initial automated reviews and the project owner's final approval. The builder checks the sample hash before applying the approved decisions.

### Report build

Open the [published PDF](../report_final/main.pdf) or run `./report_final/build.sh` from the repository root to rebuild it from the committed LaTeX source, bibliography and tables. The script uses pdfLaTeX with BibTeX or falls back to Tectonic. The IEEE class is included. Tectonic may need network access on its first run. The build replaces `report_final/main.pdf` only after compilation succeeds.

## Re-running inference

This is only needed to reproduce the raw journals themselves. You need Ollama with `ollama pull gemma3:1b`, and
the digest must be `97558784bdc9175075a72655bf360b15da17df6b3b9e5182af9f8c0c8e58ba7c`. Always write to a **new** output folder so the committed
journals are never touched:

```bash
python -m src.inference.runner run --config configs/multimwp_v2_zeroshot_ollama_gemma3_1b.yaml --output results/repro_b5/pilot_raw.jsonl
```

| Arm | Config |
|---|---|
| B1 + B4 | `configs/multimwp_v2_pilot_ollama_gemma3_1b.yaml` |
| B2 | `configs/multimwp_v2_seedcheck_ollama_gemma3_1b_seed43.yaml` |
| B3 | `configs/multimwp_v2_seedcheck_ollama_gemma3_1b_seed44.yaml` |
| B5 | `configs/multimwp_v2_zeroshot_ollama_gemma3_1b.yaml` |
| P | `configs/multimwp_v2_structure_ollama_gemma3_1b.yaml` |
| A1 | `configs/multimwp_v2_maskedsim_ollama_gemma3_1b.yaml` |
| A2 | `configs/multimwp_v2_structure_nommr_ollama_gemma3_1b.yaml` |

Greedy decoding on the same digest is expected to reproduce most responses. Exact byte equality across machines
and Ollama versions is not guaranteed; the originals used Ollama 0.40.18 on macOS.

## Report diagnostics

From the repository root, run `python scripts/verify_report_findings.py` with the project dependencies installed. The script reads saved responses and frozen plans. It checks the draft source, selected pairs, operation matches, paired changes and the four-test Holm adjustment for P versus A2. It uses NumPy seed 20261220 for 10,000 paired cluster bootstrap draws per subset and for the pooled A2 versus A1 interval. These checks are post hoc.

For Overleaf, import [the source archive](../report_final/Group30_Overleaf.zip) with main.tex as the entry point. The diagram needs TikZ. The optional [exhibit index](../report_final/exhibits.tex) compiles separately from the report directory. After a report edit, refresh the archive from that directory with the command below.

```bash
zip Group30_Overleaf.zip main.tex IEEEtran.cls references.bib generated/tab_accuracy.tex generated/tab_errors.tex additions/pipeline.tex additions/subgroups.tex additions/heldout.tex additions/drafts.tex
```
