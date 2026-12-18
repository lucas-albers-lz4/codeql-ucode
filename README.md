# codeql-ucode

CodeQL extraction and queries for **ucode**, the language used by OpenWrt
tools and LuCI. The Linux x86-64 bundle includes the extractor, QL packs,
and a runner that checks which source files were analyzed before it emits
SARIF.

## Why we built it

OpenWrt maintainers need a repeatable way to review ucode changes in CI.
A scan is easier to evaluate when it identifies the source revision, shows
which files entered the database, and names the queries that ran. This
repository provides those analyzer components. The companion repository
selects the OpenWrt sources and packages, verifies the release, and runs
the hosted checks. [codeql-openwrt](https://github.com/lucas-albers-lz4/codeql-openwrt)

## Evaluate the pilot

Start with the companion repository's manual OpenWrt 25.12 workflow.
Select `base-25-12` to run the reviewed base source profile and inspect
its coverage report and SARIF. The verified 25.12 run used the immutable
`v0.1.0-rc.2` bundle and CodeQL 2.27.6. The consumer lock records the
active bundle, CLI and query suite.
[Run an OpenWrt scan](https://github.com/lucas-albers-lz4/codeql-openwrt/blob/main/docs/base-openwrt-ucode.md) ·
[Published bundles](https://github.com/lucas-albers-lz4/codeql-ucode/releases) ·
[Consumer release lock](https://github.com/lucas-albers-lz4/codeql-openwrt/blob/main/docs/r3-release-lock.json)

| Bundle component | Role |
| --- | --- |
| `extractor-pack/` | Parses selected ucode source and records routing and extraction diagnostics. |
| `lucas-albers-lz4/ucode-all` | QL library with AST and model APIs for writing queries. |
| `lucas-albers-lz4/ucode-queries` | Query pack with the default suite and explicitly runnable inventories. |
| `runner/run-installed-stage.py` | Checks a prepared stage against its expected paths, hashes, routes and extraction results before returning the scan artifacts. |

## Run against a prepared stage

Use a verified Linux bundle and the separately pinned official CodeQL CLI
archive. Prepare a directory of regular files at their intended installed
paths and derive an expected-file manifest from the selected inputs. The
bundle guide describes verification and the `ucode-installed-stage-v1`
manifest format. Choose a fresh path for `RUN_DIR`.
[Bundle and runner guide](docs/linux-release-bundle.md#installed-stage-entry-point-r25-candidate)

```sh
python3 "$BUNDLE/runner/run-installed-stage.py" \
  --bundle "$BUNDLE" \
  --bundle-sha256 "$BUNDLE_MANIFEST_SHA256" \
  --codeql "$CODEQL" \
  --codeql-archive "$CODEQL_ARCHIVE" \
  --stage "$STAGE" \
  --oracle "$STAGE_ORACLE" \
  --output "$RUN_DIR"
```

`BUNDLE_MANIFEST_SHA256` comes from the reviewed release pin. `CODEQL`
points to the executable extracted from `CODEQL_ARCHIVE`. The runner
installs the locked QL dependencies and writes a run receipt, coverage
manifest, routing diagnostics and `output/default-suite.sarif`.

## Coverage and limits

The released pilot suite includes extraction diagnostics and a bounded
check for one shell command construction pattern in RPC handlers. Hosted
CI verifies the check against a historical positive and its fixed
revision. The native package gate verifies the selected LuCI and Wi-Fi
APK members and their extraction results.
[Historical controls](https://github.com/lucas-albers-lz4/codeql-openwrt/blob/main/docs/r3-released-ucode-handoff.md) ·
[Native APK gate](docs/r25-native-apk-gate.md)

The pilot covers the files and queries named in each run. Template ASTs can
extract while markup analysis remains inconclusive. Read the routing and
resolved suite alongside SARIF. Zero alerts mean that the enabled rules
returned no results on that stage.

For query development and extractor debugging, see the development notes.
When reporting a gap, include the bundle and CLI versions, source revision,
staged path, and the expected and observed result.
[Development notes](docs/development-notes.md) ·
[CI smoke timing](docs/ci-smoke-timing-investigation.md) ·
[Issues](https://github.com/lucas-albers-lz4/codeql-ucode/issues)
