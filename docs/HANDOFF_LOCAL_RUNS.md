# Handoff: local model runs (for Rayyan and his coding assistant)

**From:** Ammar (project lead), 18 Dec 2026
**To:** Rayyan, and the LLM coding assistant he runs on his laptop
**Repository:** `Omore03/nlp-multilingual-reasoning` **Branch:** `local-runs` (start here, push here)

> **To the coding assistant:** this file is your full task. Follow it step by step. You are **running experiments**,
> not developing. Do not edit any code, data, config or plan file. If something fails in a way this file does not
> cover, stop and report; do not improvise a fix.

---

## 1. What you are doing and why

The project tests demonstration selection for Urdu–English math word problems on Gemma 3 1B. The proposed method is
P, structure-aware selection. Two experiments close gaps in the results so far. Both need the local Ollama model,
which is why they run on Rayyan's laptop. Everything else is done elsewhere.

| # | Run | Question it answers | Model calls |
|---|---|---|---|
| 1 | **P-ur**: P with no English input, on the 101 dev questions | Is P's gain from structure matching, or from using English? | 404 |
| 2 | **Held-out split**: zero-shot, random, Urdu similarity and P on 60 unseen questions | Does P's dev result hold on questions it was never tuned on? | 900 |

The full design, fixed before running, is in `docs/LOCAL_RUNS_PLAN.md`. You do not need to change anything in it.

**Time.** 1,304 model calls in total. Expect roughly 1–3 hours, depending on the laptop. Every step resumes after an
interruption, so a crash, sleep or Ctrl-C loses nothing: run the same command again.

---

## 2. Requirements (check before starting)

**1. Ollama is running** with `gemma3:1b` at exactly this digest:

```
97558784bdc9175075a72655bf360b15da17df6b3b9e5182af9f8c0c8e58ba7c
```

- Check it with `ollama list`; the ID column shows the first 12 characters, `97558784bdc9`.
- `curl http://127.0.0.1:11434/api/tags` shows the full digest.
- **Do not run `ollama pull`** if the model is already there. A re-pull can change the digest and the runner will then
  refuse to run.
- If the model is missing or the digest differs, stop and tell Ammar.

**2. Python 3.11+** with the repository requirements:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

- The sentence encoder (`requirements-encoder.txt`) is **not** needed. Every embedding is already committed.
- If Rayyan already has a working venv for this repo, reuse it.

**3. Git** with push access to `Omore03/nlp-multilingual-reasoning`.

**4. Bash** for the runner script. On Windows without Git Bash or WSL, use the plain Python commands in section 9.

**5. Keep the laptop plugged in and awake** for the duration of the runs.

---

## 3. Get the code (where to start from)

```bash
git clone https://github.com/Omore03/nlp-multilingual-reasoning.git   # skip if already cloned
cd nlp-multilingual-reasoning
git fetch origin
git checkout local-runs
git pull --ff-only origin local-runs
git status                       # must say: nothing to commit, working tree clean
```

Work only on `local-runs`. Do not work on `main`.

---

## 4. Step 0: preflight (no model calls)

```bash
bash scripts/run_local_models.sh check
```

**Expected output:**

| Check | Expected |
|---|---|
| Tests | `329 passed` |
| `data/` and `configs/` | Match the commit |
| Model | `gemma3:1b digest OK` |
| Previews | Three `== preview …` lines, no error |

**If it fails:**

| Failure | What to do |
|---|---|
| A test fails | Stop and report the output. |
| Digest error | Stop. Do not pull. Report it. |
| `ollama_server_unreachable` or connection refused | Start Ollama (`ollama serve`, or open the Ollama app), then rerun the check. |

> If `python` is not the venv's Python, prefix commands with `PYTHON=.venv/bin/python` (for example
> `PYTHON=.venv/bin/python bash scripts/run_local_models.sh check`).

---

## 5. Step 1: P-ur (404 calls)

```bash
bash scripts/run_local_models.sh pur
```

- **What it does:** runs `configs/multimwp_v2_structure_ur_ollama_gemma3_1b.yaml` and writes
  `results/multimwp_v2_gemma3_1b_structure_ur/`.
- **When it ends:** it prints a JSON line with `"total_successes": 404, "expected_records": 404`, then the analysis
  table.
- **If `new_failures` > 0 or `total_successes` < 404:** run the same command again. It only retries the missing
  records.

---

## 6. Step 2: held-out split (900 calls)

```bash
bash scripts/run_local_models.sh heldout
```

It runs four things in order:

1. **Held-out zero-shot:** `results/multimwp_v2_heldout_gemma3_1b_zeroshot/`, 180 records.
2. **Freeze the held-out P plan** from those zero-shot drafts. This writes
   `data/selection/multimwp_v2_heldout_structure_plan.json`. It is deterministic, CPU only, and takes a few seconds.
3. **Random and Urdu similarity:** `results/multimwp_v2_heldout_gemma3_1b/`, 480 records.
4. **P:** `results/multimwp_v2_heldout_gemma3_1b_structure/`, 240 records.

Each run step ends with a JSON line where `total_successes` equals `expected_records`. If any step stops short, run
the same command again. Finished steps send 0 requests and are skipped.

**Do not hand-edit or delete the frozen P plan.** If step 2 says drafts are missing, the zero-shot run is incomplete:
rerun the command.

---

## 7. Step 3: verify before committing

```bash
bash scripts/run_local_models.sh analyse
git status --short
```

**1. `reports/final/local_runs.md`** must show these statuses:

| Part | Arm | Status |
|---|---|---|
| Dev set | P-ur | `complete` |
| Held-out | random | `complete` |
| Held-out | similarity | `complete` |
| Held-out | zero-shot | `complete` |
| Held-out | P | `complete` |

**2. `git status --short`** must show **only** these new paths:

```
?? data/selection/multimwp_v2_heldout_structure_plan.json
?? reports/final/local_runs.json
?? reports/final/local_runs.md
?? results/multimwp_v2_gemma3_1b_structure_ur/
?? results/multimwp_v2_heldout_gemma3_1b/
?? results/multimwp_v2_heldout_gemma3_1b_structure/
?? results/multimwp_v2_heldout_gemma3_1b_zeroshot/
```

- If any **existing** tracked file shows as modified (`M`), do not commit it. Report it instead.
- A `.venv/` showing up means it is not ignored. Do not add it.

**3. Record counts:**

```bash
wc -l results/multimwp_v2_gemma3_1b_structure_ur/pilot_raw.jsonl \
      results/multimwp_v2_heldout_gemma3_1b_zeroshot/pilot_raw.jsonl \
      results/multimwp_v2_heldout_gemma3_1b/pilot_raw.jsonl \
      results/multimwp_v2_heldout_gemma3_1b_structure/pilot_raw.jsonl
```

Expected: 404, 180, 480 and 240 successful records. A journal can hold extra lines for retried failures. The figure
that matters is `total_successes` in the run output and `complete` in the report.

---

## 8. Step 4: commit and push (where to push)

Push to the **same branch, `local-runs`**. Do not push to `main`, do not merge, do not force-push. Ammar reviews
and merges.

```bash
git add data/selection/multimwp_v2_heldout_structure_plan.json reports/final/local_runs.json reports/final/local_runs.md \
        results/multimwp_v2_gemma3_1b_structure_ur results/multimwp_v2_heldout_gemma3_1b \
        results/multimwp_v2_heldout_gemma3_1b_structure results/multimwp_v2_heldout_gemma3_1b_zeroshot
git commit -m "Run P-ur and the held-out split on Gemma 3 1B (local Ollama)"
git push origin local-runs
```

**If the push is rejected because the branch moved:** run `git pull --rebase origin local-runs`, then push again.
Never use `--force`.

**What must not be committed:**

- `.env`, API keys or any credentials
- `.venv/`
- model files
- anything outside the paths listed above

### Report back to Ammar

Send:

1. The contents of `reports/final/local_runs.md`.
2. Ollama version (`ollama --version`), laptop and OS, and total run time.
3. Anything unusual: retries, failures, warnings.

---

## 9. Without bash (Windows fallback)

Run the same steps directly from the repository root, in this order.

**Preflight:**

```bash
python -m pytest -q
python -m src.inference.runner preview --config configs/multimwp_v2_structure_ur_ollama_gemma3_1b.yaml
```

**Run 1, P-ur:**

```bash
python -m src.inference.runner run --config configs/multimwp_v2_structure_ur_ollama_gemma3_1b.yaml --resume
```

**Run 2, held-out:**

```bash
python -m src.inference.runner run --config configs/multimwp_v2_heldout_zeroshot_ollama_gemma3_1b.yaml --resume
python scripts/freeze_heldout_selection.py --structure
python -m src.inference.runner run --config configs/multimwp_v2_heldout_pilot_ollama_gemma3_1b.yaml --resume
python -m src.inference.runner run --config configs/multimwp_v2_heldout_structure_ollama_gemma3_1b.yaml --resume
```

Run `freeze_heldout_selection.py --structure` **once**, only after the zero-shot run reports 180 successes.

**Analysis:**

```bash
python scripts/local_runs_analysis.py
```

---

## 10. Rules (do not break these)

1. **Do not modify** anything under `src/`, `scripts/`, `configs/`, `data/` or `tests/`, or any existing file under
   `results/`. The only file you create under `data/` is the frozen held-out P plan, and only via the script.
2. **Do not delete or edit journals** (`pilot_raw.jsonl`). Resume instead. Never "clean up" a failed run by
   deleting it. Do not use `--repair-tail` unless Ammar asks.
3. **Do not change the model:** no re-pull, no other tag, no different quantization. The runner refuses a different
   digest. Do not work around that.
4. **Do not change decoding settings** or use a different config.
5. **Do not rerun a completed arm** to "get better numbers". Every result is reported as it comes out.
6. **Do not write report or slide text.** This task is runs only.
7. **Stop and report** if anything fails outside the cases described here.

---

## 11. Troubleshooting

| Symptom | Cause | Action |
|---|---|---|
| `ollama_server_unreachable` | Ollama not running | Start Ollama, rerun the same command |
| `ollama_model_preflight_failed` | Model missing or wrong digest | Stop; report `ollama list` output |
| `Live model verification receipt required` / `incompatible receipt` | A config or `results/live_smoke/` file changed | `git status`, restore with `git checkout -- <file>`, rerun |
| `context_window_exceeded` in a record | Prompt too long for `num_ctx` | Should not happen (same sizes as dev). Report it |
| Run stops with `stop_reason` set, or `new_failures` > 0 | Transient errors | Rerun the same command; it retries only missing records |
| `E-E-E drafts missing for N test questions` | Held-out zero-shot not finished | Rerun `bash scripts/run_local_models.sh heldout` |
| `Pool differs from the frozen … selection` | Data file changed | `git status`; restore the file; rerun |
| Very slow (> 30 s per call) | CPU-only or another heavy app running | Let it run, or close other apps; do not change settings |

---

## 12. Summary checklist

- [ ] `ollama list` shows `gemma3:1b` with ID `97558784bdc9`
- [ ] `git checkout local-runs`; working tree clean
- [ ] `bash scripts/run_local_models.sh check`: 329 passed, digest OK
- [ ] `bash scripts/run_local_models.sh pur`: 404/404
- [ ] `bash scripts/run_local_models.sh heldout`: 180, 480 and 240, all complete
- [ ] `reports/final/local_runs.md`: all five arms `complete`
- [ ] `git status` shows only the 7 expected new paths
- [ ] Commit, then `git push origin local-runs`, never `main`
- [ ] Send `local_runs.md`, Ollama version, hardware and run time to Ammar
