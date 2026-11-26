#!/usr/bin/env bash
# Regenerate the IEEE journal paper from frozen measurements (commit 4fcf644).
set -euo pipefail
cd "$(dirname "$0")"

echo "[1/3] figures"
python3 make_figures.py

echo "[2/3] bibtex + pdflatex"
pdflatex -interaction=nonstopmode CLOUD-3-CPU.tex >/dev/null
bibtex CLOUD-3-CPU >/dev/null
pdflatex -interaction=nonstopmode CLOUD-3-CPU.tex >/dev/null
pdflatex -interaction=nonstopmode CLOUD-3-CPU.tex >/dev/null

echo "[3/3] done"
pdfinfo CLOUD-3-CPU.pdf | grep Pages
echo "Frozen evidence commit: 4fcf644"
