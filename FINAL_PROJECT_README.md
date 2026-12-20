# Method and evaluation

## 1. Research question

How do the choice of two worked examples and the language of the prompt affect numeric answer accuracy in Urdu and English? The experiment uses in-context learning with frozen model weights.

## 2. Dataset

The [MultiMWP v2 dataset](data/processed/multimwp_v2/README.md) contains 240 demonstrations and 101 development questions. Of these questions, 31 come from MultiMWP and 70 are five variants each of 14 authored templates. The team approved 162 text corrections. The [source notes](docs/dataset_sources.md) describe the inputs and checks.

## 3. Model and prompts

All eight primary arms use Gemma 3 1B via Ollama, Q4_K_M, temperature 0, top-p 1 and generation seed 42. Each condition lists the languages of the question, demonstrations and instructions, in that order. U means Urdu and E means English. Each two-shot arm uses the same ordered pair for a question across U-U-U, U-U-E, U-E-E and E-E-E. Zero-shot omits U-E-E because it duplicates U-U-E without examples.

## 4. Baselines

B1–B3 draw random pairs with selection seeds 42, 43 and 44. B4 selects by Urdu cosine similarity. B5 uses no demonstrations. The [baseline plan](data/selection/multimwp_v2_plan.json) saves the two-shot selections.

## 5. Structure-aware selection

### 5.1 Inputs

Each pool example supplies an English worked solution. For the target, the selector uses the same model’s zero-shot English draft from B5. This gives P and A2 access to English and requires a draft generation when one is unavailable. The selector receives no target gold answer.

### 5.2 Representation

The [selector](src/selection/structure.py) extracts arithmetic operation counts and step counts. A separate similarity term uses English questions with numbers and names masked, embedded by multilingual MPNet at revision `4328cf26`.

### 5.3 Scoring

```text
agreement = 1 - abs(query_steps - demo_steps) / max(query_steps, demo_steps)
structure = 0.6 × multiset_F1(operations) + 0.4 × agreement
score = structure + 0.5 × masked_cosine_similarity
```

If a draft has no parsed steps, the selector estimates the step count from the number of quantities and drops the F1 term. Formatting changes to the draft parser increased coverage from 68 to 101 questions before the proposed runs. No fallback was needed.

### 5.4 Diversity

P selects the highest score first. For the second example it subtracts 0.5 times the candidate’s masked cosine similarity to the first pick. Ties favor the smaller ID.

### 5.5 Coverage

The [supplementary analysis](reports/final/supplementary.md) includes the completed leave-one-out pool check. P selected 52 distinct examples and reused one for 37 questions.

### 5.6 Reproduction

The [structure plan](data/selection/multimwp_v2_structure_plan.json) stores the selected pairs. The [reproduction guide](docs/REPRODUCE_FINAL.md) covers regeneration and floating-point differences.

## 6. Evaluation

### 6.1 Experimental arms

A1 uses masked English similarity alone. A2 adds structure matching. P adds diversity. Together with B1–B5 these produce seven two-shot arms of 404 responses and one zero-shot arm of 303. See the [results index](results/README.md).

The [audit](reports/final/audit.json) covers 4,435 responses. The primary comparison uses 3,131. P-ur uses an Urdu draft and Urdu similarity for another 404 development responses. The held-out runs contribute 900 responses from 60 questions drawn from the original pool, leaving 180 candidates for retrieval.

### 6.2 Scoring

Parser v2.1 extracts a numeric prediction. Missing and ambiguous predictions count as incorrect. Completed outputs at the token limit are scored as returned. See the [parser decision](docs/parser_change_2026-11-25.md) and [human-reviewed failure analysis](reports/m7/README.md).

### 6.3 Statistical comparisons

The primary comparison uses the number of conditions solved per question for P versus the mean of B1–B3. The analysis uses an exact Wilcoxon signed-rank test and a 95% bootstrap interval over 45 clusters, one per authored family and one per original question. Per-condition McNemar comparisons use Holm correction across four conditions. See [generated tables](reports/final/tables.md) and the [analysis script](scripts/final_analysis.py).

The primary results cover one model and a development set. A1 changes language and masking together. The [confirmatory runs](reports/final/local_runs.md) report the held-out evaluation and Urdu variant separately. On the three shared conditions P and zero-shot did not differ significantly overall.
