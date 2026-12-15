#!/usr/bin/env bash
set -euo pipefail

: "${DIRECT_RPC_RUN_DIR:?}"
: "${DIRECT_RPC_TOOLS_DIR:?}"
: "${CODEQL_BIN:?}"
: "${GITHUB_RUN_ID:?}"
: "${GITHUB_RUN_ATTEMPT:?}"

apk="$DIRECT_RPC_TOOLS_DIR/apk-tools-build/src/apk"
apk_source="$DIRECT_RPC_TOOLS_DIR/apk-tools-source"
bundle="$DIRECT_RPC_RUN_DIR/verified-bundle/codeql-ucode-linux"
codeql_archive="$DIRECT_RPC_TOOLS_DIR/download/codeql-linux64.zip"

test -x "$apk"
test -x "$CODEQL_BIN"
test -f "$codeql_archive"
python3 -B scripts/r25_native_apk_gate.py \
  "$apk" "$apk_source" "$DIRECT_RPC_RUN_DIR" "$bundle" "$CODEQL_BIN" \
  "$codeql_archive" "$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
