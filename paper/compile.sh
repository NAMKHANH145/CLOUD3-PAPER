#!/usr/bin/env bash
# Compile CLOUD-3-CPU.tex and/or APPENDIX.tex (Elsevier cas-dc format).
# Usage:
#   ./paper/compile.sh            # Compile both CLOUD-3-CPU.pdf and APPENDIX.pdf
#   ./paper/compile.sh main       # Compile CLOUD-3-CPU.pdf only
#   ./paper/compile.sh appendix   # Compile APPENDIX.pdf only
#   ./paper/compile.sh clean      # Clean auxiliary build files
#   ./paper/compile.sh --clean    # Clean aux files first, then compile both

set -euo pipefail

PAPER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PAPER_DIR"

CLEAN_FIRST=0
TARGET="all"

for arg in "$@"; do
  case "$arg" in
    --clean|-c) CLEAN_FIRST=1 ;;
    all|main|appendix|clean) TARGET="$arg" ;;
    -h|--help)
      sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "Unknown argument: $arg" >&2
      echo "Usage: $0 [--clean] [all|main|appendix|clean]" >&2
      exit 1
      ;;
  esac
done

clean_aux() {
  rm -f \
    CLOUD-3-CPU.aux CLOUD-3-CPU.bbl CLOUD-3-CPU.blg CLOUD-3-CPU.log \
    CLOUD-3-CPU.out CLOUD-3-CPU.spl CLOUD-3-CPU.toc \
    APPENDIX.aux APPENDIX.bbl APPENDIX.blg APPENDIX.log \
    APPENDIX.out APPENDIX.spl APPENDIX.toc
}

if [[ "$TARGET" == "clean" ]]; then
  clean_aux
  echo "[OK] Cleaned auxiliary LaTeX files in $PAPER_DIR"
  exit 0
fi

if [[ "$CLEAN_FIRST" -eq 1 ]]; then
  clean_aux
fi

compile_main() {
  echo "[BUILD] CLOUD-3-CPU.tex (pdflatex -> bibtex -> pdflatex x2)..."
  pdflatex -interaction=nonstopmode -halt-on-error CLOUD-3-CPU.tex > /tmp/compile_main_1.log 2>&1
  bibtex CLOUD-3-CPU > /tmp/compile_main_bib.log 2>&1
  pdflatex -interaction=nonstopmode -halt-on-error CLOUD-3-CPU.tex > /tmp/compile_main_2.log 2>&1
  pdflatex -interaction=nonstopmode -halt-on-error CLOUD-3-CPU.tex > /tmp/compile_main_3.log 2>&1

  local pages overfulls
  pages=$(grep -oE "Output written on CLOUD-3-CPU\.pdf \([0-9]+ pages" /tmp/compile_main_3.log || true)
  overfulls=$(grep -c "Overfull \\\\hbox" /tmp/compile_main_3.log || true)
  echo "[OK] ${pages:-CLOUD-3-CPU.pdf compiled}) | Overfull hboxes: ${overfulls}"
}

compile_appendix() {
  echo "[BUILD] APPENDIX.tex (pdflatex x3)..."
  pdflatex -interaction=nonstopmode -halt-on-error APPENDIX.tex > /tmp/compile_app_1.log 2>&1
  pdflatex -interaction=nonstopmode -halt-on-error APPENDIX.tex > /tmp/compile_app_2.log 2>&1
  pdflatex -interaction=nonstopmode -halt-on-error APPENDIX.tex > /tmp/compile_app_3.log 2>&1

  local pages overfulls
  pages=$(grep -oE "Output written on APPENDIX\.pdf \([0-9]+ pages" /tmp/compile_app_3.log || true)
  overfulls=$(grep -c "Overfull \\\\hbox" /tmp/compile_app_3.log || true)
  echo "[OK] ${pages:-APPENDIX.pdf compiled}) | Overfull hboxes: ${overfulls}"
}

case "$TARGET" in
  all)
    compile_main
    compile_appendix
    ;;
  main)
    compile_main
    ;;
  appendix)
    compile_appendix
    ;;
esac

echo "[DONE] PDFs ready:"
ls -lh CLOUD-3-CPU.pdf APPENDIX.pdf 2>/dev/null || true
