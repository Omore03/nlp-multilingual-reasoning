# M7 error categories (fixed before annotation)

Each sampled failure gets one primary category and, if a second cause clearly contributed, one secondary
category. Use `multiple` (8) as the primary only when two or more causes are each sufficient on their own and
no single one dominates; still name them in `secondary`.

| Code | Category | Assign when |
|---|---|---|
| 1 `wrong_operation` | Wrong mathematical operation | The steps follow the right plan shape but at least one operation is wrong (e.g. adds where it should subtract, multiplies where it should divide). |
| 2 `wrong_structure` | Incorrect reasoning structure | The plan itself is wrong: missing or extra steps, wrong quantities combined, an intermediate result not carried forward, answering a different question. |
| 3 `arithmetic` | Arithmetic error | The plan and operations are right but a computed value is wrong (a step `a op b = r` with the wrong `r`). |
| 4 `urdu_comprehension` | Urdu comprehension error | The response misreads the Urdu question (wrong quantity, relation or entity) in a way that the English question would not cause, or answers in a garbled or wrong language that breaks the solution. Only for conditions with an Urdu question (U-U-U, U-U-E, U-E-E). |
| 5 `demo_copy` | Copying or transfer from demonstrations | The response reuses numbers, entities or the exact step pattern of a shown demonstration that does not fit the target question. |
| 6 `extraction_format` | Answer extraction or formatting failure | The reasoning reaches the gold value but the final marker is missing, ambiguous or holds a different number, so the scorer cannot credit it. |
| 7 `truncation_repetition` | Truncation or repetitive output | The response hits the token limit or loops, and that is why no correct final answer is produced. |
| 8 `multiple` | Multiple contributing errors | See above. |
| 9 `other` | Other or ambiguous | None of the above fits, or the evidence does not support a confident call. Explain in `evidence`. |

Confidence: `high` (evidence is explicit in the response), `medium` (most likely reading), `low` (genuinely unclear).

Deterministic flags in `sample.jsonl` (`truncated`, `repetition`, `parse_status`, `gold_in_response`,
`arithmetic_errors`, `gold_ops`, `response_ops`, `demo_numbers_copied`) are evidence, not labels: a flagged
arithmetic mismatch can come from an equation the model wrote about a wrong quantity, for example.
