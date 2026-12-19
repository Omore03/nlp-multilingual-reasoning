#!/usr/bin/env bash
# Regenerate tables/figures from committed results, then compile the report.
set -euo pipefail
cd "$(dirname "$0")/.."
python scripts/make_figures.py
python scripts/make_report_tables.py
cd report_final
pdflatex -interaction=nonstopmode main.tex >/dev/null || true
bibtex main >/dev/null || true
pdflatex -interaction=nonstopmode main.tex >/dev/null || true
pdflatex -interaction=nonstopmode main.tex | grep -E "Output written|Warning: (Citation|Reference)" || true
echo "pages: $(pdfinfo main.pdf 2>/dev/null | awk '/^Pages/{print $2}')"
