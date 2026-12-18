#!/usr/bin/env bash
# Local confirmatory runs on Gemma 3 1B via Ollama (docs/LOCAL_RUNS_PLAN.md, docs/HANDOFF_LOCAL_RUNS.md).
# Run from anywhere; it switches to the repository root. Needs Ollama serving gemma3:1b with the pinned digest.
#
#   bash scripts/run_local_models.sh check     # preflight only: tests, plans, prompt previews, model digest
#   bash scripts/run_local_models.sh pur       # 1. P-ur on the dev set                        404 calls
#   bash scripts/run_local_models.sh heldout   # 2. held-out: zero-shot, freeze P, B1+B4, P     660 calls
#   bash scripts/run_local_models.sh all       # check, pur, heldout, analysis
#   bash scripts/run_local_models.sh analyse   # rebuild reports/final/local_runs.{json,md}
#
# Safe to rerun after any interruption: every step resumes its own journal and never touches other runs.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python}
DIGEST=97558784bdc9175075a72655bf360b15da17df6b3b9e5182af9f8c0c8e58ba7c

run() { echo "== run $1"; "$PY" -m src.inference.runner run --config "configs/$1.yaml" --resume; }
preview() { echo "== preview $1"; "$PY" -m src.inference.runner preview --config "configs/$1.yaml" >/dev/null; }

check() {
  echo "== tests"; "$PY" -m pytest -q
  echo "== plans are the committed ones"
  git diff --quiet -- data/ configs/ || { echo "data/ or configs/ differ from the commit; stop" >&2; exit 1; }
  echo "== model digest"
  "$PY" - "$DIGEST" <<'EOF'
import json, sys, urllib.request
tags = json.load(urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=10))
found = [m['digest'] for m in tags['models'] if m['name'] == 'gemma3:1b']
if found != [sys.argv[1]]:
    sys.exit(f'gemma3:1b digest is {found}, expected {sys.argv[1]}; do not re-pull, report this')
print('gemma3:1b digest OK')
EOF
  preview multimwp_v2_structure_ur_ollama_gemma3_1b
  preview multimwp_v2_heldout_zeroshot_ollama_gemma3_1b
  preview multimwp_v2_heldout_pilot_ollama_gemma3_1b
}

pur() { run multimwp_v2_structure_ur_ollama_gemma3_1b; }

heldout() {
  run multimwp_v2_heldout_zeroshot_ollama_gemma3_1b
  if [ ! -f data/selection/multimwp_v2_heldout_structure_plan.json ]; then
    echo "== freeze held-out P plan from the zero-shot E-E-E drafts"
    "$PY" scripts/freeze_heldout_selection.py --structure
  fi
  run multimwp_v2_heldout_pilot_ollama_gemma3_1b
  run multimwp_v2_heldout_structure_ollama_gemma3_1b
}

analyse() { "$PY" scripts/local_runs_analysis.py; cat reports/final/local_runs.md; }

case "${1:-}" in
  check) check ;;
  pur) pur; analyse ;;
  heldout) heldout; analyse ;;
  all) check; pur; heldout; analyse ;;
  analyse) analyse ;;
  *) echo "usage: $0 check|pur|heldout|all|analyse" >&2; exit 2 ;;
esac
