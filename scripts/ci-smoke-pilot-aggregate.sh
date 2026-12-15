#!/usr/bin/env bash
# A missing, cancelled, skipped, or failed job must never pass the pilot gate.
set -euo pipefail
for result in "${UCI_RESULT:-}" "${OTHER_A_RESULT:-}" "${OTHER_B_RESULT:-}" "${SNAPSHOT_RESULT:-}"; do
    if [[ "$result" != success ]]; then
        echo "Pilot job did not succeed: $result" >&2
        exit 1
    fi
done
