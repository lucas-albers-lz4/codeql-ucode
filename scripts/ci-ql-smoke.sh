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

# Shards are selected by the hosted workflow. The serial entrypoint remains dynamic.
shard="${1:-serial}"
if [[ $# -gt 1 || ( "$shard" != serial && "$shard" != uci && "$shard" != other &&
                    "$shard" != other-a && "$shard" != other-b ) ]]; then
    echo "usage: $0 [serial|uci|other|other-a|other-b]" >&2
    exit 2
fi

# Measured split of the 68 non-UCI wrappers. Keep the measured order: the
# second group creates the M3 database before its two reuse consumers.
other_a_scripts=(
    scripts/m3-smoke.sh
    scripts/markup-ast-smoke.py
    scripts/markup-cfg-smoke.py
    scripts/markup-creation-smoke.py
    scripts/markup-association-smoke.py
    scripts/m4-backend-declarations-smoke.sh
    scripts/m4-open-read-model-smoke.sh
    scripts/m4-template-call-arguments-smoke.sh
    scripts/m4-rename-model-smoke.sh
    scripts/m4-receiver-provenance-smoke.sh
    scripts/m4-fs-binding-smoke.sh
    scripts/m4-viable-source-callable-smoke.sh
    scripts/m4-imported-fs-readlink-smoke.sh
    scripts/m4-ssa-smoke.sh
    scripts/m4-encode-content-smoke.sh
    scripts/m4-simple-call-jump-smoke.sh
    scripts/m4-parameter-node-smoke.sh
    scripts/m4-single-return-system-shape-smoke.sh
    scripts/m4-stat-model-smoke.sh
    scripts/m4-namespace-stat-smoke.sh
    scripts/m4-staged-routing-smoke.sh
    scripts/m4-rpc-ownership-smoke.sh
    scripts/m4-call-get-argument-smoke.sh
    scripts/m4-arrow-cfgscope-smoke.sh
    scripts/m4-formal-variables-smoke.sh
    scripts/m4-quote-smoke.sh
    scripts/m4-request-args-scope-smoke.sh
    scripts/m4-models-callee-smoke.sh
    scripts/m4-init-action-guard-smoke.sh
    scripts/m4-receiver-alias-smoke.sh
    scripts/m4-uci-helper-observation-smoke.sh
    scripts/m4-getblock-effect-table-smoke.sh
    scripts/m4-variable-order-controls-smoke.sh
    scripts/m4-setblockdetect-effect-table-smoke.sh
    scripts/m4-smoke.sh
    scripts/m4-flow-summary-smoke.sh
)
other_b_scripts=(
    scripts/m4-setlocaltime-construction-smoke.sh
    scripts/m4-models-local-helper-smoke.sh
    scripts/m4-models-fs-popen-smoke.sh
    scripts/m4-open-wx-model-smoke.sh
    scripts/m4-mkdir-model-smoke.sh
    scripts/m4-store-read-smoke.sh
    scripts/m4-wol-query-local-smoke.sh
    scripts/m4-block-device-smoke.sh
    scripts/m4-get-a-call-smoke.sh
    scripts/m4-receiver-direct-copy-smoke.sh
    scripts/m4-content-encoding-smoke.sh
    scripts/m4-identity-arrow-smoke.sh
    scripts/m4-jump-local-smoke.sh
    scripts/m4-return-out-smoke.sh
    scripts/m4-luci-sys-status-exec-smoke.sh
    scripts/m4-value-flow-smoke.sh
    scripts/m4-markup-bridge-smoke.sh
    scripts/m4-switch-scope-smoke.sh
    scripts/m4-parameter-position-smoke.sh
    scripts/m4-switch-break-smoke.sh
    scripts/m4-rest-value-smoke.sh
    scripts/m4-variable-order-smoke.sh
    scripts/m4-system-lexical-smoke.sh
    scripts/m4-sys-smoke.sh
    scripts/m4-call-get-identifier-smoke.sh
    scripts/m4-cfg-smoke.sh
    scripts/m4-analysis-kind-inventory-smoke.sh
    scripts/m4-system-rpc-smoke.sh
    scripts/m4-dispatcher-formvalue-smoke.sh
    scripts/m4-ubus-call-smoke.sh
    scripts/m4-fixed-helpers-smoke.sh
    scripts/m4-imported-callee-smoke.sh
)
uci_script=scripts/m4-uci-commit-model-smoke.sh

if [[ "$shard" != serial ]]; then
    if [[ -n "${UCI_COMMIT_PREFLIGHT_ONLY:-}" ]]; then
        echo "UCI_COMMIT_PREFLIGHT_ONLY is forbidden in shards" >&2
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
    # Every hosted shard checks the complete inventory before any smoke.
    actual=$(mktemp)
    expected=$(mktemp)
    assigned=''
    expected_other=''
    trap 'rm -f "$actual" "$expected"; [[ -z "${assigned:-}" ]] || rm -f "$assigned"; [[ -z "${expected_other:-}" ]] || rm -f "$expected_other"' EXIT
    { for s in scripts/m3-smoke.sh scripts/markup-ast-smoke.py scripts/markup-cfg-smoke.py scripts/markup-creation-smoke.py scripts/markup-association-smoke.py scripts/m4-smoke.sh scripts/m4-*-smoke.sh; do [[ ! -f "$s" ]] || printf '%s\n' "$s"; done
    } | LC_ALL=C sort > "$actual"
    LC_ALL=C sort scripts/ci-smoke-inventory.txt > "$expected"
    if ! diff -u "$expected" "$actual"; then
        echo "smoke inventory changed; classify every wrapper before running shards" >&2
        exit 1
    fi

    if [[ "$shard" == other-a || "$shard" == other-b ]]; then
        assigned=$(mktemp)
        expected_other=$(mktemp)
        for s in "${other_a_scripts[@]}" "${other_b_scripts[@]}"; do
            if [[ ! -f "$s" ]]; then
                echo "assigned smoke wrapper is missing: $s" >&2
                exit 1
            fi
            if ! grep -Fxq "$s" "$expected"; then
                echo "unclassified smoke assignment: $s" >&2
                exit 1
            fi
        done
        printf '%s\n' "${other_a_scripts[@]}" "${other_b_scripts[@]}" | LC_ALL=C sort > "$assigned"
        LC_ALL=C grep -Fxv "$uci_script" "$expected" | LC_ALL=C sort > "$expected_other"
        if ! diff -u "$expected_other" "$assigned"; then
            echo "smoke partitions must assign every non-UCI wrapper exactly once" >&2
            exit 1
        fi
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
    run_timed shard_extractor_pack_build bash scripts/create-extractor-pack.sh
    run_timed m4-uci-commit-model-smoke.sh bash scripts/m4-uci-commit-model-smoke.sh
    exit 0
fi

if [[ "$shard" == other-a || "$shard" == other-b ]]; then
    # M3 builds the extractor for other-a; other-b has no initial builder.
    if [[ "$shard" == other-b ]]; then
        run_timed shard_extractor_pack_build bash scripts/create-extractor-pack.sh
    fi
    if [[ "$shard" == other-a ]]; then
        cohort_scripts=("${other_a_scripts[@]}")
    else
        cohort_scripts=("${other_b_scripts[@]}")
    fi
    for s in "${cohort_scripts[@]}"; do
        case "$s" in
            scripts/m3-smoke.sh) run_timed m3_smoke bash "$s" ;;
            scripts/markup-ast-smoke.py) run_timed markup_ast_smoke python3 "$s" ;;
            scripts/markup-cfg-smoke.py) run_timed markup_cfg_smoke python3 "$s" ;;
            scripts/markup-creation-smoke.py) run_timed markup_creation_smoke python3 "$s" ;;
            scripts/markup-association-smoke.py) run_timed markup_association_smoke python3 "$s" ;;
            *.py) run_timed "$(basename "$s")" python3 "$s" ;;
            *) run_timed "$(basename "$s")" bash "$s" ;;
        esac
    done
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
