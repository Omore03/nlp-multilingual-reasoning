# M7 error analysis

| File | What it is |
|---|---|
| `CATEGORIES.md` | Category definitions, fixed before annotation |
| `sample.jsonl` | The 80 sampled failures with question, intended calculation, demos, full response and deterministic flags (`scripts/m7_sample_failures.py`) |
| `sample_flags.csv` | Flags only, one row per item |
| `reviews/reviewer_A.jsonl`, `reviews/reviewer_B.jsonl` | Two independent AI-assisted classifications (B read the items in reverse order) |
| `reviews/adjudication.jsonl` | AI adjudication of the 12 primary-label disagreements, with rationale |
| `reviews/approved.json` | Final decisions for all 80 items, tied to the reviewed sample by SHA-256 |
| `annotations.jsonl`, `annotations.csv` | Final labels: primary, secondary, evidence, confidence, review method (`scripts/m7_build_annotations.py`) |
| `summary.json`, `tables.md`, `table_errors.tex` | Counts by arm and by condition; agreement statistics |

**Sampling.** From the incorrect responses of P (structure) and B4 (Urdu similarity), the script draws 10 per
condition with `random.Random(20261219)`, after sorting by question ID. That gives 2 arms × 4 conditions × 10 = 80
items. Every cell had at least 10 failures.

**Review method.** Two AI reviewers worked independently from the same definitions and could not see each other's
output. They agreed on 68 of 80 primary labels (Cohen's κ = 0.79). A separate AI pass adjudicated the remaining 12:
5 sided with reviewer A, 7 with reviewer B. The project owner confirmed human review and approval of all 80 revised labels on 18 December 2026. Seven primary labels and 17 additional secondary labels changed. One evidence note was clarified. Agreement and confidence describe the initial reviews. The final decisions are in [approved.json](reviews/approved.json). For multiple errors the secondary column joins the contributing categories with ` + `.

**Reading the counts.** Each arm has exactly 10 failures per condition in the sample, so the counts describe what
failures look like, not how often they happen. P fails less often overall: 159 of 404 responses, against 183 of 404 for B4.

**Correction made.** The arithmetic flag treated `-5 + 18 = 13` as an error because it dropped the leading minus.
This was fixed on 18 Dec, with a regression test in `tests/test_final_integration.py`. The flags changed for 3 items;
the sampled items stayed the same.
