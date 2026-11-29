#!/usr/bin/env bash
# Issue #182 Phase 1 markup-bridge smoke: build a DB over the synthetic fixtures
# and assert the per-rule witness table. Bounded syntactic association across a
# model-dependent interpolation boundary (not localFlowStep, not path_found).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

CODEQL="${CODEQL_BINARY:-codeql}"
if [[ -z "${CODEQL_EXTRACTOR_UCODE_ROOT:-}" ]]; then
  export CODEQL_EXTRACTOR_UCODE_ROOT="$ROOT/extractor-pack"
fi
PACK="$CODEQL_EXTRACTOR_UCODE_ROOT"
STAGE="$ROOT/ql/test/markup-bridge"
WORK="${MARKUP_BRIDGE_WORK:-$(mktemp -d)}"
KEEP_WORK=0
[[ -n "${MARKUP_BRIDGE_WORK:-}" ]] && KEEP_WORK=1
DB="$WORK/db"
EV="$WORK/evidence"
mkdir -p "$EV"
if [[ "$KEEP_WORK" == "0" ]]; then trap 'rm -rf "$WORK"' EXIT; fi

source "$ROOT/scripts/ql-smoke-pack-install.sh"
install_smoke_packs

# The pinned extractor pack's dbscheme predates the additive dynamic_import
# relations in ql/lib/ucode.dbscheme. We align only this smoke's OWN database
# (post-finalize) to ql/lib so local-library queries are compatible. The shared
# extractor pack and binary are left untouched: the other smokes resolve a
# published ucode-all whose dbscheme matches the pack. See docs/issue-182-markup-bridge.md.
QLPATH="$PACK:$ROOT/ql/lib:$ROOT/ql/src"
"$CODEQL" database init "$DB" -l ucode -s "$STAGE" --search-path="$PACK" >"$EV/db-build.log" 2>&1
(
  cd "$STAGE"
  CODEQL_UCODE_STAGED_ROOT="$STAGE" "$CODEQL" database index-files "$DB" -l ucode \
    --include='**/*.uc' --include='**/*.ut' >>"$EV/db-build.log" 2>&1
)
"$CODEQL" database finalize "$DB" >>"$EV/db-build.log" 2>&1
if [[ -f "$ROOT/ql/lib/ucode.dbscheme" && -f "$DB/db-ucode/ucode.dbscheme" ]]; then
  cp "$ROOT/ql/lib/ucode.dbscheme" "$DB/db-ucode/ucode.dbscheme"
fi

python3 "$ROOT/scripts/markup-bridge-verify.py" \
  --db "$DB" --wt "$ROOT" --qlpath "$QLPATH" --evidence "$EV" --codeql "$CODEQL"
echo "PASS: m4 markup-bridge smoke"