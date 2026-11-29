#!/usr/bin/env bash
# Extract one fixture and compare the inventory and extraction diagnostics.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PACK="$ROOT/extractor-pack"
WORK="$(cd "$(mktemp -d)" && pwd -P)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/source"
cp "$ROOT/ql/test/analysis-kind-inventory/control.uc" "$WORK/source/control.uc"
source "$ROOT/scripts/ql-smoke-pack-install.sh"
install_smoke_packs
SEARCH="$PACK:$ROOT/ql/lib:$ROOT/ql/src"
codeql database init "$WORK/db" --language=ucode --search-path="$SEARCH" --source-root="$WORK/source"
codeql database index-files "$WORK/db" --language=ucode --include='**/control.uc' --working-dir="$WORK/source"
cp "$WORK/db/trap/ucode/routing.json" "$WORK/routing.json"
codeql database finalize "$WORK/db"
for query in diagnostics/SuccessfullyExtractedFiles diagnostics/ExtractionErrors inventory/AnalysisKindInventory; do
  label="${query##*/}"
  codeql query run "$ROOT/ql/src/$query.ql" --database="$WORK/db" --search-path="$SEARCH" --output="$WORK/$label.bqrs" --threads=1
  codeql bqrs decode --format=csv "$WORK/$label.bqrs" --output="$WORK/$label.csv"
done
codeql bqrs decode --format=json --entities=id,string "$WORK/AnalysisKindInventory.bqrs" --output="$WORK/AnalysisKindInventory.json"
python3 "$ROOT/scripts/analysis-kind-inventory-verify.py" "$WORK"
# Deliberately break the union exclusion in an isolated pack copy. The same
# oracle must detect the resulting loss of the identifier unknown rows.
mkdir -p "$WORK/mutant/ql"
cp "$ROOT/.codeqlmanifest.json" "$WORK/mutant/"
cp -R "$ROOT/ql/lib" "$ROOT/ql/src" "$WORK/mutant/ql/"
python3 - "$WORK/mutant/ql/lib/codeql/ucode/AnalysisKindInventory.qll" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
s = p.read_text()
old = 'not kind = ["declaration", "primary_expression"]'
assert s.count(old) == 1
p.write_text(s.replace(old, 'kind != ["declaration", "primary_expression"]'))
PY
MUTSEARCH="$PACK:$WORK/mutant/ql/lib:$WORK/mutant/ql/src"
codeql query run "$WORK/mutant/ql/src/inventory/AnalysisKindInventory.ql" --database="$WORK/db" --search-path="$MUTSEARCH" --output="$WORK/mutant.bqrs" --threads=1
codeql bqrs decode --format=csv "$WORK/mutant.bqrs" --output="$WORK/mutant.csv"
python3 "$ROOT/scripts/analysis-kind-inventory-verify.py" "$WORK" --mutant
