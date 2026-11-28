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

# The pinned extractor binary embeds a dbscheme that predates the additive
# dynamic_import relations in ql/lib/ucode.dbscheme. Align the local pack copy's
# dbscheme metadata to ql/lib so the DB is query-compatible; the extractor binary
# itself is unchanged (sha256 8204f818...). See docs/issue-182-markup-bridge.md.
if [[ -f "$ROOT/ql/lib/ucode.dbscheme" && -f "$PACK/ucode.dbscheme" ]]; then
  if ! diff -q "$ROOT/ql/lib/ucode.dbscheme" "$PACK/ucode.dbscheme" >/dev/null 2>&1; then
    cp "$ROOT/ql/lib/ucode.dbscheme" "$PACK/ucode.dbscheme"
  fi
fi

QLPATH="$PACK:$ROOT/ql/lib:$ROOT/ql/src"
"$CODEQL" database init "$DB" -l ucode -s "$STAGE" --search-path="$PACK" >"$EV/db-build.log" 2>&1
(
  cd "$STAGE"
  CODEQL_UCODE_STAGED_ROOT="$STAGE" "$CODEQL" database index-files "$DB" -l ucode \
    --include='**/*.uc' --include='**/*.ut' >>"$EV/db-build.log" 2>&1
)
"$CODEQL" database finalize "$DB" >>"$EV/db-build.log" 2>&1

python3 "$ROOT/scripts/markup-bridge-verify.py" \
  --db "$DB" --wt "$ROOT" --qlpath "$QLPATH" --evidence "$EV" --codeql "$CODEQL"
echo "PASS: m4 markup-bridge smoke"