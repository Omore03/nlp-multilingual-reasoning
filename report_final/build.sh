#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
build=$(mktemp -d)
trap 'rm -f "$build"/main.{aux,bbl,blg,log,out,pdf} && rmdir "$build"' EXIT
if command -v pdflatex >/dev/null && command -v bibtex >/dev/null; then
    compile() {
        pdflatex -halt-on-error -interaction=nonstopmode -output-directory="$build" main.tex
    }
    compile
    (cd "$build" && BIBINPUTS="$OLDPWD:" bibtex main)
    compile
    compile
elif command -v tectonic >/dev/null; then
    tectonic --outdir "$build" main.tex
else
    echo "Install pdfLaTeX and BibTeX or Tectonic to build the report." >&2
    exit 1
fi
cp "$build/main.pdf" main.pdf
