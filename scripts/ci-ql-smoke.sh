#!/usr/bin/env bash
# CI gate: M3 extractor+query smoke, then any M4 smokes present on this ref.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

# Bash's SECONDS counter is available on the Ubuntu hosted runner and keeps
# this wrapper dependency-free. Each phase reports its result before returning
# the child's status, so set -e cannot hide a failed phase's timing.
run_timed() {
	local name="$1"
	shift
	local started="$SECONDS"
	local status
	if ! printf 'TIMING START name=%s\n' "$name"; then
		printf 'failed to report timing start for %s\n' "$name" >&2 || true
		return 1
	fi
	# Bash disables errexit in a function invoked by this conditional. Any
	# in-process function passed here must explicitly return its failures.
	if "$@"; then
		status=0
	else
		status=$?
	fi
	local elapsed=$((SECONDS - started))
	local report_status=0
	if (( status == 0 )); then
		if printf 'TIMING END name=%s outcome=PASS elapsed_seconds=%s exit_code=0\n' "$name" "$elapsed"; then
			:
		else
			report_status=$?
		fi
	else
		if printf 'TIMING END name=%s outcome=FAIL elapsed_seconds=%s exit_code=%s\n' "$name" "$elapsed" "$status"; then
			:
		else
			report_status=$?
		fi
	fi
	if (( status != 0 )); then
		return "$status"
	fi
	return "$report_status"
}

check_codeql_cli() {
	if ! command -v codeql >/dev/null; then
		echo "codeql CLI not on PATH" >&2
		return 1
	fi
}

run_timed codeql_cli_check check_codeql_cli

# Readiness belongs to this invocation, never a previous run or caller.
unset CODEQL_UCODE_SMOKE_PACKS_READY
source "$ROOT/scripts/ql-smoke-pack-install.sh"
run_timed smoke_pack_install install_smoke_packs
export CODEQL_UCODE_SMOKE_PACKS_READY="$ROOT"

echo "== M3 smoke =="
run_timed m3_smoke bash scripts/m3-smoke.sh

echo "== Markup AST smoke =="
run_timed markup_ast_smoke python3 scripts/markup-ast-smoke.py

echo "== Markup CFG smoke =="
run_timed markup_cfg_smoke python3 scripts/markup-cfg-smoke.py

echo "== Markup creation smoke =="
run_timed markup_creation_smoke python3 scripts/markup-creation-smoke.py

echo "== Markup association smoke =="
run_timed markup_association_smoke python3 scripts/markup-association-smoke.py

shopt -s nullglob
m4_scripts=()
for s in scripts/m4-smoke.sh scripts/m4-*-smoke.sh; do
	[[ -f "$s" ]] || continue
	m4_scripts+=("$s")
done
if [[ ${#m4_scripts[@]} -eq 0 ]]; then
	echo "no M4 smoke scripts on this ref (expected until M4 PRs merge)"
	exit 0
fi

for s in "${m4_scripts[@]}"; do
	echo "== $(basename "$s") =="
	run_timed "$(basename "$s")" bash "$s"
done
