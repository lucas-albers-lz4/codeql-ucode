#!/usr/bin/env python3
"""Authenticate pinned OpenWrt 25.12 APKs and run the bundled stage producer."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time


CONSUMER_URL = "https://github.com/lucas-albers-lz4/codeql-openwrt.git"
CONSUMER_COMMIT = "b3e786cd2ee46850bf1292e2967db42dff9a46e1"
CONSUMER_TREE = "d37c3ddb2e7b2df8e1c3d3b01018c9b70af6c989"
FIXTURE_ROOT = "evidence/native-apk-25-12"
FIXTURE_TREE = "c35d5eb8a288dde79c056734dde2069f2988846c"
FIXTURE_LOCK_SHA256 = "c0e8e77ef60c8338737f9b471fab15a29b1facb6042700ad22575678a2761e5f"
APK_TOOLS_COMMIT = "b5a31c0d865342ad80be10d68f1bb3d3ad9b0866"
APK_TOOLS_TREE = "6c55e2dde776573f314211f72a37c7b8a3f98b4a"
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 5 * 1024 * 1024
MAX_APK_BYTES = 4 * 1024 * 1024
PACKAGE_IDS = ("luci-base", "wifi-scripts")
FEEDS = {
    "luci-base": "https://downloads.openwrt.org/releases/25.12.6/packages/x86_64/luci/",
    "wifi-scripts": "https://downloads.openwrt.org/releases/25.12.6/packages/x86_64/base/",
}
FIXTURE_PATHS = {
    "README.md", "lock.json", "openwrt-25.12.pem",
    "luci-base/luci-base-26.345.78775~a82301f.apk", "luci-base/oracle.json",
    "luci-base/packages.adb", "wifi-scripts/oracle.json", "wifi-scripts/packages.adb",
    "wifi-scripts/wifi-scripts-1.0-r1.apk",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha256(path: Path, limit: int = MAX_FILE_BYTES) -> str:
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= limit,
            f"expected a bounded regular file: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(64 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require_file_sha256(path: Path, expected: str, label: str,
                        limit: int = MAX_FILE_BYTES) -> str:
    observed = file_sha256(path, limit)
    require(observed == expected, f"{label} digest differs from pin")
    return observed


def write_new(path: Path, data: bytes) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def clean_env(home: Path, tmp: Path, *, git: bool = False) -> dict[str, str]:
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp.mkdir(mode=0o700, parents=True, exist_ok=True)
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(home),
           "TMPDIR": str(tmp), "XDG_CACHE_HOME": str(home / ".cache"),
           "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC"}
    if git:
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
                   GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="https:file")
    return env


def command(label: str, argv: list[str | Path], root: Path, receipts: list[dict], *,
            env: dict[str, str], cwd: Path | None = None, timeout: int = 300) -> bytes:
    args = [str(arg) for arg in argv]
    time_path = root / "commands" / f"{label}.time"
    timed = sys.platform.startswith("linux") and Path("/usr/bin/time").is_file()
    actual = ["/usr/bin/time", "-v", "-o", str(time_path), *args] if timed else args
    started = time.monotonic()
    result = subprocess.run(actual, cwd=cwd or root, env=env, capture_output=True,
                            check=False, timeout=timeout)
    elapsed = round(time.monotonic() - started, 3)
    record = {"label": label, "argv": args, "exit_status": result.returncode,
              "elapsed_seconds": elapsed, "stdout_sha256": sha256(result.stdout or b""),
              "stdout_bytes": len(result.stdout or b"")}
    if timed and time_path.is_file():
        match = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)",
                          time_path.read_text(errors="replace"))
        record["peak_rss_kb"] = int(match.group(1)) if match else None
    else:
        record["peak_rss_kb"] = None
    if result.stderr:
        error_path = root / "commands" / f"{label}.stderr"
        write_new(error_path, result.stderr)
        record["stderr"] = str(error_path.relative_to(root))
    receipts.append(record)
    require(result.returncode == 0, f"{label} failed with status {result.returncode}")
    return result.stdout


def parse_tree(data: bytes) -> dict[str, tuple[str, str]]:
    entries = {}
    for row in data.split(b"\0"):
        if not row:
            continue
        header, separator, raw_path = row.partition(b"\t")
        require(bool(separator), "malformed consumer tree listing")
        mode, kind, _ = header.decode("ascii").split()
        path = raw_path.decode("utf-8")
        require(path not in entries, f"duplicate consumer path: {path}")
        entries[path] = (mode, kind)
    return entries


def validate_fixture_paths(entries: dict[str, tuple[str, str]]) -> None:
    expected = {f"{FIXTURE_ROOT}/{path}" for path in FIXTURE_PATHS}
    require(set(entries) == expected,
            f"consumer fixture path set differs: missing={sorted(expected-set(entries))} "
            f"extra={sorted(set(entries)-expected)}")
    require(all(mode == "100644" and kind == "blob" for mode, kind in entries.values()),
            "consumer fixture contains a non-regular or executable entry")


def fetch_fixtures(destination: Path, root: Path, commands: list[dict]) -> dict:
    """Fetch the pinned commit into a temporary bare store and export fixture blobs only."""
    require(not destination.exists() and not destination.is_symlink(),
            "consumer fixture destination already exists")
    destination.mkdir(mode=0o700)
    env = clean_env(root / "home/git", root / "tmp/git", git=True)
    with tempfile.TemporaryDirectory(prefix="consumer-objects-", dir=root / "tmp") as temp:
        store = Path(temp) / "consumer.git"
        command("consumer-git-init", ["git", "init", "--bare", "--quiet", store],
                root, commands, env=env)
        command("consumer-git-origin", ["git", "-C", store, "remote", "add", "origin",
                CONSUMER_URL], root, commands, env=env)
        command("consumer-git-promisor", ["git", "-C", store, "config",
                "remote.origin.promisor", "true"], root, commands, env=env)
        command("consumer-git-filter", ["git", "-C", store, "config",
                "remote.origin.partialclonefilter", "blob:none"], root, commands, env=env)
        command("consumer-git-fetch", ["git", "-C", store, "fetch", "--no-tags", "--depth=1",
                "--filter=blob:none", "origin", CONSUMER_COMMIT], root, commands,
                env=env, timeout=300)
        commit = command("consumer-git-commit", ["git", "-C", store, "rev-parse",
                f"{CONSUMER_COMMIT}^{{commit}}"], root, commands, env=env).decode().strip()
        tree = command("consumer-git-tree", ["git", "-C", store, "rev-parse",
                f"{CONSUMER_COMMIT}^{{tree}}"], root, commands, env=env).decode().strip()
        fixture_tree = command("consumer-git-fixture-tree", ["git", "-C", store, "rev-parse",
                f"{CONSUMER_COMMIT}:{FIXTURE_ROOT}"], root, commands, env=env).decode().strip()
        require((commit, tree, fixture_tree) == (CONSUMER_COMMIT, CONSUMER_TREE, FIXTURE_TREE),
                "consumer commit or native APK fixture tree differs from pin")
        raw_listing = command("consumer-git-list-fixtures", ["git", "-C", store, "ls-tree", "-r",
                "-z", "--full-tree", CONSUMER_COMMIT, "--", FIXTURE_ROOT], root, commands, env=env)
        entries = parse_tree(raw_listing)
        validate_fixture_paths(entries)
        fixture_root = destination / FIXTURE_ROOT
        files, total = {}, 0
        for path in sorted(FIXTURE_PATHS - {"README.md"}):
            content = command(f"consumer-blob-{len(files)}", ["git", "-C", store, "cat-file",
                "blob", f"{CONSUMER_COMMIT}:{FIXTURE_ROOT}/{path}"], root, commands,
                env=env, timeout=300)
            limit = MAX_APK_BYTES if path.endswith(".apk") else MAX_FILE_BYTES
            require(0 < len(content) <= limit, f"fixture blob exceeds byte budget: {path}")
            total += len(content)
            require(total <= MAX_TOTAL_BYTES, "consumer fixture set exceeds byte budget")
            write_new(fixture_root / path, content)
            files[path] = {"sha256": sha256(content), "bytes": len(content)}
    lock_sha = require_file_sha256(destination / FIXTURE_ROOT / "lock.json",
                                   FIXTURE_LOCK_SHA256, "consumer fixture lock", 64 * 1024)
    return {"commit": CONSUMER_COMMIT, "tree": CONSUMER_TREE, "fixture_tree": FIXTURE_TREE,
            "fixture_lock_sha256": lock_sha, "files": files, "fixture_bytes": total}


def load_lock(root: Path) -> tuple[dict, dict, bytes]:
    fixture_root = root / FIXTURE_ROOT
    lock_path = fixture_root / "lock.json"
    require_file_sha256(lock_path, FIXTURE_LOCK_SHA256, "native APK fixture lock", 64 * 1024)
    lock = json.loads(lock_path.read_bytes())
    require(lock.get("release_series") == "25.12" and lock.get("reference_release") == "25.12.6" and
            lock.get("architecture") == "x86_64" and set(lock.get("packages", {})) == set(PACKAGE_IDS),
            "native APK lock scope differs")
    key_path = fixture_root / "openwrt-25.12.pem"
    key = key_path.read_bytes()
    require(sha256(key) == lock.get("key_sha256"), "OpenWrt key digest differs from lock")
    for package_id in PACKAGE_IDS:
        profile = lock["packages"][package_id]
        require(profile.get("feed_url") == FEEDS[package_id] and
                re.fullmatch(r"[0-9a-f]{64}", profile.get("index_sha256", "")),
                f"{package_id} feed/index pin differs")
        archive = profile.get("archive", {})
        name = archive.get("name", "")
        require(PurePosixPath(name).name == name and name.endswith(".apk") and
                re.fullmatch(r"[0-9a-f]{64}", archive.get("sha256", "")),
                f"{package_id} archive pin is malformed")
        oracle = profile.get("oracle", {})
        require(re.fullmatch(r"[0-9a-f]{64}", oracle.get("sha256", "")) and
                type(oracle.get("regular_member_count")) is int and
                profile.get("expected_default_suite_result_count") == 0,
                f"{package_id} source oracle pin is malformed")
        package_dir = fixture_root / package_id
        require_file_sha256(package_dir / "packages.adb", profile["index_sha256"],
                            f"{package_id} signed index")
        require_file_sha256(package_dir / name, archive["sha256"],
                            f"{package_id} APK archive", MAX_APK_BYTES)
        require_file_sha256(package_dir / "oracle.json", oracle["sha256"],
                            f"{package_id} source oracle")
    return lock, lock["packages"], key


def apk_env(home: Path, tmp: Path) -> dict[str, str]:
    return clean_env(home, tmp)


def apk_args(apk: Path, apk_root: Path, keys: Path, repositories: Path) -> list[str | Path]:
    return [apk, "--root", apk_root, "--keys-dir", keys, "--arch", "x86_64", "--no-cache",
            "--repositories-file", repositories]


def stage_package(package_id: str, apk: Path, fixture_root: Path, root: Path,
                  keys: Path, profile: dict, commands: list[dict]) -> dict:
    work = root / "fixtures" / package_id
    work.mkdir(mode=0o700)
    fixture = fixture_root / package_id
    name, archive_sha = profile["archive"]["name"], profile["archive"]["sha256"]
    index = work / "packages.adb"
    archive = work / name
    write_new(index, (fixture / "packages.adb").read_bytes())
    write_new(archive, (fixture / name).read_bytes())
    repositories = work / "repositories"
    write_new(repositories, (index.as_uri() + "\n").encode())
    apk_root = work / "root"
    apk_root.mkdir(mode=0o700)
    env = apk_env(work / "home", work / "tmp")
    base = apk_args(apk, apk_root, keys, repositories)
    command(f"{package_id}-verify-index", [*base, "verify", index], root, commands, env=env)
    index_check = commands[-1]
    fetched = work / "fetched"
    fetched.mkdir(mode=0o700)
    command(f"{package_id}-fetch", [*base, "fetch", "--output", fetched, package_id],
            root, commands, env=env)
    fetch_check = commands[-1]
    packages = list(fetched.iterdir())
    require(len(packages) == 1 and packages[0].name == name,
            f"{package_id} native fetch returned an unexpected archive set")
    require_file_sha256(packages[0], archive_sha, f"{package_id} native fetched APK", MAX_APK_BYTES)
    require_file_sha256(archive, archive_sha, f"{package_id} fixture APK", MAX_APK_BYTES)
    short = "luci" if package_id == "luci-base" else "wifi"
    stage = root / f"stage-{short}"
    stage.mkdir(mode=0o700)
    # This untrusted-byte parser only extracts authenticated bytes; no package installation occurs.
    command(f"{package_id}-extract", [*base, "--allow-untrusted", "extract", "--no-chown",
            "--destination", stage, packages[0]], root, commands, env=env)
    extract_check = commands[-1]
    return {"package": package_id, "index_sha256": profile["index_sha256"],
            "archive_name": name, "archive_sha256": archive_sha,
            "oracle_sha256": profile["oracle"]["sha256"],
            "index_verification": index_check, "native_fetch": fetch_check,
            "extract": extract_check, "stage_path": stage.name}


def run_producer(package_id: str, apk_env: dict[str, str], root: Path, bundle: Path,
                 codeql: Path, codeql_archive: Path, commands: list[dict]) -> dict:
    short = "luci" if package_id == "luci-base" else "wifi"
    output = root / f"run-{short}"
    fixture = root / "data" / FIXTURE_ROOT / package_id
    manifest_sha = file_sha256(bundle / "bundle-manifest.json", 4 * 1024 * 1024)
    command(f"{package_id}-producer", [sys.executable, "-B", bundle / "runner/run-installed-stage.py",
            "--bundle", bundle, "--bundle-sha256", manifest_sha, "--codeql", codeql,
            "--codeql-archive", codeql_archive, "--stage", root / f"stage-{short}",
            "--oracle", fixture / "oracle.json", "--output", output], root, commands,
            env=apk_env, cwd=bundle, timeout=1800)
    coverage = json.loads((output / "output/coverage-manifest.json").read_bytes())
    oracle = json.loads((fixture / "oracle.json").read_bytes())
    successes = sum(record["successful_count"] for record in coverage["files"])
    failures = sum(record["extraction_error_count"] for record in coverage["files"])
    inconclusive = sum(record["route"]["status"] == "inconclusive" for record in coverage["files"])
    expected_successes = sum(record["expect_success"] for record in oracle["files"])
    expected_inconclusive = sum(record["route"]["status"] == "inconclusive"
                                for record in oracle["files"])
    require(len(coverage["files"]) == len(oracle["files"]) and
            successes == expected_successes and failures == 0 and
            inconclusive == expected_inconclusive and coverage["sarif"]["result_count"] == 0,
            f"{package_id} producer summary differs from pinned oracle")
    return {"member_count": len(coverage["files"]), "successful_count": successes,
            "inconclusive_count": inconclusive, "extraction_error_count": failures,
            "sarif_result_count": coverage["sarif"]["result_count"],
            "coverage_sha256": file_sha256(output / "output/coverage-manifest.json")}


def qualify(apk: Path, apk_source: Path, run_dir: Path, bundle: Path,
            codeql: Path, codeql_archive: Path, run_id: str) -> None:
    require(run_dir.is_dir() and not run_dir.is_symlink() and run_dir.resolve() == run_dir,
            "producer run directory must be a real run-owned directory")
    require(shutil.disk_usage(run_dir).free >= 15 * 1024**3,
            "native APK gate requires 15 GiB free run space")
    root = run_dir / "r25"
    require(not root.exists() and not root.is_symlink(), "native package run path already exists")
    root.mkdir(mode=0o700)
    (root / "commands").mkdir(mode=0o700)
    (root / "tmp").mkdir(mode=0o700)
    (root / "keys").mkdir(mode=0o700)
    (root / "fixtures").mkdir(mode=0o700)
    commands = []
    try:
        consumer = fetch_fixtures(root / "data", root, commands)
        fixture_root = root / "data" / FIXTURE_ROOT
        lock, profiles, key = load_lock(root / "data")
        write_new(root / "keys/openwrt-25.12.pem", key)
        apk_source = apk_source.resolve(strict=True)
        git_environment = clean_env(root / "home/apk-git", root / "tmp/apk-git", git=True)
        source_commit = command("apk-tools-commit", ["git", "-C", apk_source, "rev-parse", "HEAD"],
            root, commands, env=git_environment).decode().strip()
        source_tree = command("apk-tools-tree", ["git", "-C", apk_source, "rev-parse",
            "HEAD^{tree}"], root, commands, env=git_environment).decode().strip()
        require(source_commit == APK_TOOLS_COMMIT and source_tree == APK_TOOLS_TREE,
                "apk-tools source differs from pinned 3.0.5 commit/tree")
        apk = apk.resolve(strict=True)
        tool_env = apk_env(root / "home/apk-version", root / "tmp/apk-version")
        version = command("apk-tools-version", [apk, "--version"], root, commands,
                          env=tool_env).decode().strip()
        require("apk-tools 3.0.5" in version, "unexpected apk-tools executable version")
        bundle = bundle.resolve(strict=True)
        codeql, codeql_archive = codeql.resolve(strict=True), codeql_archive.resolve(strict=True)
        bundle_manifest_sha = file_sha256(bundle / "bundle-manifest.json", 4 * 1024 * 1024)
        bundle_manifest = json.loads((bundle / "bundle-manifest.json").read_bytes())
        preflight = {"schema": "ucode-native-apk-preflight-v1", "run_id": run_id,
            "consumer": consumer, "apk_tools_commit": source_commit, "apk_tools_tree": source_tree,
            "apk_tools_version": version, "apk_sha256": file_sha256(apk, 64 * 1024 * 1024),
            "fixture_lock_sha256": FIXTURE_LOCK_SHA256,
            "producer_commit": bundle_manifest.get("producer_commit"),
            "producer_bundle_manifest_sha256": bundle_manifest_sha,
            "codeql_archive_sha256": file_sha256(codeql_archive, 1024 * 1024 * 1024)}
        write_new(root / "preflight.json", (json.dumps(preflight, indent=2, sort_keys=True) + "\n").encode())
        package_receipts = {package_id: stage_package(package_id, apk, fixture_root, root,
            root / "keys", profiles[package_id], commands) for package_id in PACKAGE_IDS}
        for package_id in PACKAGE_IDS:
            short = "luci" if package_id == "luci-base" else "wifi"
            artifact = {"schema": "ucode-native-apk-artifact-v1", **consumer,
                        **package_receipts[package_id], "feed_url": profiles[package_id]["feed_url"]}
            write_new(root / f"{short}-artifact-receipt.json",
                      (json.dumps(artifact, indent=2, sort_keys=True) + "\n").encode())
        producer_env = apk_env(root / "home/producer", root / "tmp/producer")
        producer_receipts = {package_id: run_producer(package_id, producer_env, root, bundle,
            codeql, codeql_archive, commands) for package_id in PACKAGE_IDS}
        for package_id in PACKAGE_IDS:
            short = "luci" if package_id == "luci-base" else "wifi"
            run_receipt = json.loads((root / f"run-{short}/receipt.json").read_bytes())
            stage = {"schema": "ucode-native-apk-stage-v1",
                     "consumer_commit": CONSUMER_COMMIT, "package": package_id,
                     "source": package_receipts[package_id], "runner": run_receipt}
            write_new(root / f"stage-{short}-receipt.json",
                      (json.dumps(stage, indent=2, sort_keys=True) + "\n").encode())
        result = {"schema": "ucode-native-apk-result-v1", "run_id": run_id,
            "consumer_commit": CONSUMER_COMMIT,
            "producer": producer_receipts, "packages": package_receipts,
            "release_series": lock["release_series"]}
        write_new(root / "result.json", (json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    finally:
        write_new(root / "commands.json",
                  (json.dumps({"commands": commands}, indent=2, sort_keys=True) + "\n").encode())


def main() -> int:
    if len(sys.argv) != 8:
        print("usage: r25_native_apk_gate.py APK_BIN APK_SOURCE RUN_DIR BUNDLE CODEQL CODEQL_ARCHIVE RUN_ID",
              file=sys.stderr)
        return 2
    try:
        qualify(*(Path(arg) for arg in sys.argv[1:7]), sys.argv[7])
    except Exception as error:
        print(f"native APK producer gate failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
