#!/usr/bin/env bash
# Direct and nested ubus.call syntax inventories.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
TMP_ROOT="$(mktemp -d)"
trap 'rm -rf "$TMP_ROOT"' EXIT
SRC="$TMP_ROOT/ql/test/extractor-smoke"
mkdir -p "$SRC/usr/share/rpcd/ucode"
cp "$ROOT/ql/test/extractor-smoke/usr/share/rpcd/ucode/luci" "$SRC/usr/share/rpcd/ucode/luci"
# The extractor's existing fixture allowlist includes ssa_pos.
cp "$ROOT/ql/test/extractor-smoke/ubus_call_controls" "$SRC/ssa_pos"
PACK="$ROOT/extractor-pack"
DB="$ROOT/.codeql-database/m4-ubus-call"
QLPATH="$PACK:$ROOT/ql/lib:$ROOT/ql/src"
if [[ ! -x "$PACK/tools/linux64/extractor" ]]; then
	bash scripts/create-extractor-pack.sh
fi
source "$ROOT/scripts/ql-smoke-pack-install.sh"
install_smoke_packs
rm -rf "$DB"
mkdir -p .codeql-database
codeql database init "$DB" --language=ucode --search-path="$PACK" --source-root="$SRC"
codeql database index-files --language=ucode \
	--include='**/rpcd/ucode/luci' --include='**/ssa_pos' \
	--working-dir="$SRC" "$DB"
codeql database finalize "$DB"
codeql query run "$ROOT/ql/src/diagnostics/ExtractionErrors.ql" --database="$DB" \
	--search-path="$QLPATH" --output="$DB/errors.bqrs"
codeql bqrs decode --format=csv "$DB/errors.bqrs" > "$DB/errors.csv"
codeql query run "$ROOT/ql/src/m4/UbusCallInventory.ql" --database="$DB" \
	--search-path="$QLPATH" --output="$DB/ubus.bqrs"
codeql bqrs decode --format=csv "$DB/ubus.bqrs" > "$DB/ubus.csv"
codeql query run "$ROOT/ql/src/m4/CliUbusSyntax.ql" --database="$DB" \
	--search-path="$QLPATH" --output="$DB/cli-ubus.bqrs"
codeql bqrs decode --format=json --entities=id,url,string "$DB/cli-ubus.bqrs" > "$DB/cli-ubus.json"
python3 - <<'PY'
from collections import Counter
import csv
import json
import sys

errors = list(csv.reader(open('.codeql-database/m4-ubus-call/errors.csv')))[1:]
if errors:
    sys.exit(f'extraction errors in inventory inputs: {errors}')
rows = list(csv.reader(open('.codeql-database/m4-ubus-call/ubus.csv')))[1:]
print(rows)
expected = {'ubus_call fact in luci at line 663',
            'ubus_call fact in luci at line 671',
            'ubus_call fact in ssa_pos at line 2'}
actual = [row[1] for row in rows if len(row) >= 2]
if set(actual) != expected or len(rows) != len(expected):
    sys.exit(f'expected {expected}, got {actual} ({len(rows)} rows)')
print('ubus.call direct member inventory and controls passed')

with open('.codeql-database/m4-ubus-call/cli-ubus.json') as stream:
    inventory = json.load(stream)['#select']['tuples']
expected_syntax = Counter([
    ('usr/share/rpcd/ucode/luci', 663, 17, 'ubus'),
    ('usr/share/rpcd/ucode/luci', 671, 15, 'ubus'),
    ('ssa_pos', 2, 1, 'ubus'),
    ('ssa_pos', 12, 1, 'model.ubus'),
])
actual_syntax = Counter(tuple(row[1:]) for row in inventory)
if actual_syntax != expected_syntax or len({row[0]['id'] for row in inventory}) != len(inventory):
    sys.exit(f'expected exact call entities at {expected_syntax}, got {actual_syntax}')
print('CLI ubus syntax inventory and controls passed')
PY
