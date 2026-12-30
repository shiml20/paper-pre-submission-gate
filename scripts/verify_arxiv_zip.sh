#!/usr/bin/env bash
# Verify an arXiv submission ZIP compiles cleanly in BOTH:
#   Mode A: arXiv pure pdflatex (using precompiled .bbl, no bibtex)
#   Mode B: Fresh pdflatex + bibtex build (without .bbl)
#
# Usage:
#   bash scripts/verify_arxiv_zip.sh /path/to/arxiv-ready.zip main.tex
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <arxiv.zip> [main.tex]" >&2
  exit 2
fi

ZIP_PATH="$1"
MAIN_TEX="${2:-main.tex}"
BASE="${MAIN_TEX%.tex}"

if [[ -d "/Library/TeX/texbin" ]]; then
  export PATH="/Library/TeX/texbin:$PATH"
fi

TMP_ROOT="$(mktemp -d /tmp/verify_arxiv_XXXXXX)"
trap 'rm -rf "$TMP_ROOT"' EXIT

echo "=== Inspecting ZIP contents ==="
if unzip -l "$ZIP_PATH" | grep -E "\.(aux|log|out|blg|fls|fdb_latexmk|synctex\.gz)$" >/dev/null; then
  echo "ERROR: Build junk files found inside $ZIP_PATH!" >&2
  exit 1
fi

mkdir -p "$TMP_ROOT/modeA"
unzip -q "$ZIP_PATH" -d "$TMP_ROOT/modeA"
if [[ ! -f "$TMP_ROOT/modeA/${BASE}.bbl" ]]; then
  echo "ERROR: Precompiled ${BASE}.bbl is missing from $ZIP_PATH!" >&2
  exit 1
fi

echo "=== Mode A: arXiv pure pdflatex (3 passes, with ${BASE}.bbl) ==="
(
  cd "$TMP_ROOT/modeA"
  pdflatex -interaction=nonstopmode "$MAIN_TEX" >/dev/null
  pdflatex -interaction=nonstopmode "$MAIN_TEX" >/dev/null
  pdflatex -interaction=nonstopmode "$MAIN_TEX" >"$TMP_ROOT/modeA.out" 2>&1
)
if grep -E "(Undefined|Warning.*Citation|Warning.*Reference|^! )" "$TMP_ROOT/modeA.out"; then
  echo "ERROR: Mode A produced warnings/errors!" >&2
  exit 1
fi
PAGES_A=$(pdfinfo "$TMP_ROOT/modeA/${BASE}.pdf" 2>/dev/null | awk '/^Pages:/ {print $2}')
echo "Mode A PASS: ${PAGES_A} pages, 0 errors/undefined refs."

mkdir -p "$TMP_ROOT/modeB"
unzip -q "$ZIP_PATH" -d "$TMP_ROOT/modeB"
rm -f "$TMP_ROOT/modeB/${BASE}.bbl"

echo "=== Mode B: Fresh pdflatex + bibtex (without ${BASE}.bbl) ==="
(
  cd "$TMP_ROOT/modeB"
  pdflatex -interaction=nonstopmode "$MAIN_TEX" >/dev/null
  bibtex "$BASE" >"$TMP_ROOT/bibtex.out" 2>&1
  pdflatex -interaction=nonstopmode "$MAIN_TEX" >/dev/null
  pdflatex -interaction=nonstopmode "$MAIN_TEX" >"$TMP_ROOT/modeB.out" 2>&1
)
if grep -E "(Undefined|Warning.*Citation|Warning.*Reference|^! )" "$TMP_ROOT/modeB.out"; then
  echo "ERROR: Mode B produced warnings/errors!" >&2
  exit 1
fi
PAGES_B=$(pdfinfo "$TMP_ROOT/modeB/${BASE}.pdf" 2>/dev/null | awk '/^Pages:/ {print $2}')
echo "Mode B PASS: ${PAGES_B} pages, 0 errors/undefined refs."

if [[ "$PAGES_A" != "$PAGES_B" ]]; then
  echo "ERROR: Page count differs between Mode A ($PAGES_A) and Mode B ($PAGES_B)!" >&2
  exit 1
fi

echo "ALL CHECKS PASSED (${PAGES_A} pages, identical across Mode A and Mode B)."
