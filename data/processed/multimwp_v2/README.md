# MultiMWP v2: corrected question text

v2 is `multimwp_v1` (240 demonstrations, 101 development questions) with errors in the question text fixed. **v1 is unchanged.** Earlier MultiMWP runs are tied to v1, and v2 needs its own config, run identity and output path.

Question text and review fields change. IDs, splits, answers, worked solutions, families and source metadata are identical to v1, and the English and Urdu versions of each question still contain the same numbers. `scripts/build_multimwp_v2.py` generates every file here from v1 plus `corrections.json`.

| File | Contents |
| --- | --- |
| `corrections.json` | Every content correction, with category, reason and an `approved` flag. Edit this file, not the outputs |
| `demo_pool.jsonl`, `dev.jsonl` | Built datasets |
| `changes.csv` | Old and new text for every edit, including spacing-only edits |
| `manifest.json` | Input and output hashes and counts |

## Follow-up evaluation

The [split script](../../../scripts/make_heldout_split.py) draws 60 questions from this pool and saves the remaining 180 candidates alongside them in [multimwp_v2_heldout](../multimwp_v2_heldout/). The primary runs use the full pool.

## What was fixed

All 271 items of the earlier v1 set (240 demonstrations and 31 development questions) were read in both languages, plus one question from each of the 14 new templates. This produced 162 corrections across 136 items, plus 28 spacing-only edits. The main kinds of fix:

- **Meaning changes (20).** The Urdu asked a different question from the English. Examples: `2831` "12 tables have left" became "12 tables remain" (answer 96, not 256). In `0788` the giver and receiver were reversed (17, not 7). `2533`, `2817`, `2274` and `1822` lost "each". `2349` used کل for both "yesterday" and "in total". `1123` was unreadable. `3157` translated parrots and parakeets both as طوطے.
- **Mistranslated words (54).** For example, coloring book became رنگین کتاب, cobbler became موچی (shoemaker), chicken wings became پنکھ, "treat" became علاج, marbles became سنگ مرمر, puzzle became پہیلی (riddle), "wait on" became انتظار, and Billy became بلی (cat). In the new library template, "lent" became دیں (gave).
- **Inconsistent names and objects (32).** The same person or object was spelled two ways in one question, for example کمل/کمال, ایلیس/ایلس, موزے/جرابیں, ڈائمز/پیسے.
- **Grammar and typos (56).** Garbled English questions, "bargin", "Hoe much", "shopping card", and stray spaces before punctuation.

## Review status

Hussain Baqar approved all 162 text corrections on 16 December 2026. `review.json` records the approval, and the current manifest reports zero pending corrections, zero pending demonstrations, and zero pending development questions. The final runs use these reviewed files. See the [reproduction guide](../../../docs/REPRODUCE_FINAL.md) for validation and testing.

For subsequent corrections, every new entry should begin as `"approved": false` and receive its own review. An item with an unapproved correction is written with `verified: false`. Corrected development questions also receive `review_status: pending_correction_review` and `answer_review_status: pending_correction_review`; the prior review applies to the old wording. The runner refuses a demonstration pool containing unverified items. To review future edits:

1. Read `changes.csv` and filter out the `format` rows.
2. In `corrections.json`, set `"approved": true` on each accepted correction. Rewrite `new`, or delete the entry, for any you reject.
3. Run `python scripts/build_multimwp_v2.py`, then `python -m pytest -q tests/test_multimwp_v2.py`.

If every correction was accepted as written, one command records the approval, the reviewer's name and the date in `review.json` and `manifest.json`:

```bash
python scripts/build_multimwp_v2.py --approve-all --reviewed-by "Full Name" --review-date 2026-12-16
```

`python scripts/build_multimwp_v2.py --check` fails if the built files are out of date.

## Known limits not fixed here

- Some English source questions are odd but answerable as written: `1584` (eggs per hen per day), `2762` ("impressed 2436 fans"), `1659` ("Radha balls"), `2474`, `2825`. They are left unchanged.
- The development set has template families. The 70 new questions are 14 templates with 5 numeric variants each, and 7 of those templates use the same `a*b-c` calculation. The earlier 31 also include variants of one story: four Elise money questions (`2282`, `2867`–`2869`), two Kamal/Sunil/Nimal age questions (`1478`, `1561`) and two Faye coloring-book questions (`2785`, `3152`). Analyse by family, with tests paired by question.
- No development question is a near-copy of a demonstration. The highest content-word overlap is 0.38, for `2481` against `2479`.
- MultiMWP is public and may appear in model training data. The 70 newly written questions are less exposed.
