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

# Shards are opt-in for the hosted pilot. The serial entrypoint remains dynamic.
shard="${1:-serial}"
if [[ $# -gt 1 || ( "$shard" != serial && "$shard" != uci && "$shard" != other ) ]]; then
    echo "usage: $0 [serial|uci|other]" >&2
    exit 2
fi
if [[ "$shard" != serial ]]; then
    if [[ -n "${UCI_COMMIT_PREFLIGHT_ONLY:-}" ]]; then
        echo "UCI_COMMIT_PREFLIGHT_ONLY is forbidden in the pilot" >&2
        exit 1
    fi
    # Candidate names in the established M3, M4 and markup families must
    # be classified as aggregate entrypoints or known implementation helpers.
    for s in scripts/m3-smoke.sh scripts/m3-smoke.py scripts/m3-*-smoke.sh scripts/m3-*-smoke.py \
             scripts/m4-smoke.sh scripts/m4-smoke.py scripts/m4-*-smoke.sh scripts/m4-*-smoke.py \
             scripts/markup-*-smoke.sh scripts/markup-*-smoke.py; do
        [[ -f "$s" ]] || continue
        case "$s" in
            scripts/markup-call-controls-smoke.py|scripts/m4-receiver-alias-smoke.py|scripts/m4-receiver-direct-copy-smoke.py|scripts/m4-wol-query-local-smoke.py) ;;
            *) if ! grep -Fxq "$s" scripts/ci-smoke-inventory.txt; then
                echo "unclassified smoke candidate: $s" >&2; exit 1
               fi ;;
        esac
    done
    # Compare the complete discovered wrapper inventory against the reviewed list.
    # Both shards perform this check before executing any smoke.
    actual=$(mktemp)
    expected=$(mktemp)
    trap 'rm -f "$actual" "$expected"' EXIT
    { for s in scripts/m3-smoke.sh scripts/markup-ast-smoke.py scripts/markup-cfg-smoke.py scripts/markup-creation-smoke.py scripts/markup-association-smoke.py scripts/m4-smoke.sh scripts/m4-*-smoke.sh; do [[ ! -f "$s" ]] || printf '%s\n' "$s"; done
    } | LC_ALL=C sort > "$actual"
    LC_ALL=C sort scripts/ci-smoke-inventory.txt > "$expected"
    if ! diff -u "$expected" "$actual"; then
        echo "smoke inventory changed; classify every wrapper before running the pilot" >&2
        exit 1
    fi
fi

run_timed codeql_cli_check check_codeql_cli

# Readiness belongs to this invocation, never a previous run or caller.
unset CODEQL_UCODE_SMOKE_PACKS_READY
source "$ROOT/scripts/ql-smoke-pack-install.sh"
run_timed smoke_pack_install install_smoke_packs
export CODEQL_UCODE_SMOKE_PACKS_READY="$ROOT"

if [[ "$shard" == uci ]]; then
    # The UCI wrapper expects a previously built extractor, normally supplied by M3.
    run_timed pilot_extractor_pack_build bash scripts/create-extractor-pack.sh
    run_timed m4-uci-commit-model-smoke.sh bash scripts/m4-uci-commit-model-smoke.sh
    exit 0
fi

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
    if [[ "$shard" == other && "$s" == scripts/m4-uci-commit-model-smoke.sh ]]; then continue; fi
	echo "== $(basename "$s") =="
	run_timed "$(basename "$s")" bash "$s"
done
