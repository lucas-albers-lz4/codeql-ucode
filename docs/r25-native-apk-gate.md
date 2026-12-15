# Native OpenWrt 25.12 APK producer gate

## Decision and revisions

Replace the live forced-IPK inputs in the direct RPC candidate gate and the
Linux release-candidate gate with the signed native 25.12.6 LuCI base and
Wi-Fi APKs. Keep the IPK staging and artifact helpers for offline compatibility
tests. The existing source controls, candidate bundle verification and release
checks remain in their workflows.

Producer base: `570adad811b0bb8e25495fb45b648af6ca2da9d0` (tree
`ea3bcd395e8268b62cf1c0c1a13d65b16db2c2dc`). The fixture source is consumer
commit `b3e786cd2ee46850bf1292e2967db42dff9a46e1`, root tree
`d37c3ddb2e7b2df8e1c3d3b01018c9b70af6c989`, fixture tree
`c35d5eb8a288dde79c056734dde2069f2988846c`, lock SHA-256
`c0e8e77ef60c8338737f9b471fab15a29b1facb6042700ad22575678a2761e5f`.
The gate fetches that public commit into a temporary bare object store and
exports only the exact fixture paths. It never checks out or executes consumer
files.

## Authentication and stage boundary

The gate builds apk-tools 3.0.5 from commit
`b5a31c0d865342ad80be10d68f1bb3d3ad9b0866` and tree
`6c55e2dde776573f314211f72a37c7b8a3f98b4a`. It checks the fixture lock and
its pinned key, index, archive and oracle digests; verifies each signed index;
fetches only the named package through that local index; and requires the
fetched archive to match both the lock and committed archive digest. It then
extracts into fresh run-owned stages. Extraction does not install packages or
run package scripts. The existing bundled `run-installed-stage.py` validates
the full stage inventory and hashes before analysis. It then checks routes,
diagnostics, query results and SARIF in the producer output.

The Git, apk and producer child processes receive a run-owned `HOME`/`TMPDIR`
and a reduced environment without GitHub credentials. The package step has no
`GH_TOKEN`; it uses the candidate bundle already verified by the source gate.
The direct workflow disables checkout credential persistence. The existing
IPK fetch code is retained only in offline tests.

## Oracle and gate map

The source-first package oracles and exact index/archive digests are pinned by
the consumer lock. The positive package identities are LuCI base (79 regular
members, 18 expected extraction successes, 8 inconclusive markup routes) and
Wi-Fi scripts (32 regular members, 17 successes, zero inconclusive routes).
The bundled runner remains the path/hash/route/error/SARIF oracle. Producer
summary assertions require exact member and success totals, zero extraction
errors and zero default-suite SARIF results. The earlier consumer qualification
included empty-key and substituted-archive controls; this producer gate reuses
the same signed fixture pair and its native fetch boundary.

Both `.github/workflows/direct-rpc-release-gate.yml` and
`.github/workflows/publish-linux-release.yml` run the focused offline admission
test, build the shared pinned apk-tools helper, then call
`scripts/r25-package-gate.sh`. Direct source positives and fixed controls run
before package qualification. The publish workflow still verifies and packages
the candidate release only after the package gate passes.

The gate retains the existing `$DIRECT_RPC_RUN_DIR/r25/` stage receipt,
artifact receipt and `run-luci` / `run-wifi` paths used by artifact upload and
release payload creation. It also records the fetched commit/tree, tool build,
command exit statuses, elapsed time, peak RSS when `/usr/bin/time` is present,
and package summary. The package job requires 15 GiB free in its run-owned
workspace; apk-tools uses the same two-worker build and dependencies as the
reviewed consumer check.

Scope is limited to these two official x86_64 25.12.6 packages. It does not
qualify other feeds, package installations, a complete root filesystem or
general APK extraction safety.
