#!/usr/bin/env python3
"""Verify extraction against a small pinned slice of upstream ucode tests."""

import argparse
from collections import Counter
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import time
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "tests/fixtures/upstream-ucode/manifest.json"
UPSTREAM = "https://github.com/ucode-lang/ucode.git"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked_path(value):
    path = PurePosixPath(value)
    if not path.parts or path.is_absolute() or ".." in path.parts or path.as_posix() != value or path.parts[0] not in (
        "examples", "tests",
    ):
        raise ValueError(f"invalid fixture path: {value}")
    return path


def testcase_bodies(original, source, *, multi_case):
    if not multi_case:
        bodies = re.findall(rb"(?ms)^-- Testcase --\n(.*?)^-- End --$", original)
        if len(bodies) != 1:
            raise ValueError(f"expected one testcase body: {source}")
        return bodies

    # The upstream runner trims section markers but preserves body bytes.
    # Support only its expectation-first, default-template layout here.
    lines = io.BytesIO(original).readlines()
    markers = [(index, marker) for index, marker in enumerate(map(bytes.strip, lines))
               if marker.startswith(b"-- ") and marker.endswith(b"--")]
    count, remainder = divmod(len(markers), 4)
    pair = [b"-- Expect stdout --", b"-- End --", b"-- Testcase --", b"-- End --"]
    if not count or remainder or [marker for _, marker in markers] != pair * count:
        raise ValueError(f"unsupported multi-case layout: {source}")
    return [b"".join(lines[markers[index + 2][0] + 1:markers[index + 3][0]])
            for index in range(0, len(markers), 4)]


def prepare(upstream, stage, manifest, env):
    def git(*argv):
        return subprocess.check_output(["git", "-C", upstream, *argv], env=env)

    commit = manifest["commit"]
    if git("rev-parse", f"{commit}^{{tree}}").decode().strip() != manifest["tree"]:
        raise ValueError("upstream fixture tree differs from the pin")
    cases = {}
    ordinals = {}
    for fixture in manifest["fixtures"]:
        source = checked_path(fixture["upstream"])
        relative = checked_path(fixture["stage_path"])
        entry = git("ls-tree", "-z", commit, "--", str(source))
        fields, name = entry.rstrip(b"\0").split(b"\t", 1)
        mode, kind, blob = fields.decode().split()
        if (name.decode() != str(source) or mode not in ("100644", "100755")
                or kind != "blob" or blob != fixture["git_blob"]):
            raise ValueError(f"fixture Git identity differs: {source}")
        original = git("cat-file", "blob", blob)
        body = original
        if source.suffix == "":
            multi_case = "case_ordinal" in fixture
            bodies = testcase_bodies(original, source, multi_case=multi_case)
            ordinal = fixture.get("case_ordinal", 1)
            if multi_case:
                if (type(ordinal) is not int or not 1 <= ordinal <= len(bodies)
                        or fixture["mode"] != "template"
                        or relative != source.with_suffix(f".case-{ordinal}.ut")):
                    raise ValueError(f"invalid stage identity for testcase {ordinal}: {relative}")
                expected, selected = ordinals.setdefault(source, (len(bodies), Counter()))
                selected[ordinal] += 1
            body = bodies[ordinal - 1]
        if (digest(original) != fixture["fixture_sha256"] or digest(body) != fixture["stage_sha256"]
                or relative.suffix != (".ut" if fixture["mode"] == "template" else ".uc")):
            raise ValueError(f"fixture bytes or staged mode differ: {source}")
        dest = stage / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(body)
        cases[str(relative)] = fixture
    for source, (expected, selected) in ordinals.items():
        if selected != Counter(range(1, expected + 1)):
            raise ValueError(f"incomplete or duplicate testcase ordinals: {source}")
    return cases


def verify(stage, cases, routing, successes, errors):
    def path_for(entity):
        parsed = urlsplit(entity["url"]["uri"])
        if parsed.scheme != "file" or parsed.netloc:
            raise ValueError(f"unexpected diagnostic URI: {parsed.geturl()}")
        return Path(unquote(parsed.path)).relative_to(stage).as_posix()

    routes = Counter((row["installed_path"], row["classification"], row["reason"])
                     for row in routing["decisions"])
    extracted = Counter(path_for(row[0]) for row in successes)
    reported = {path: [] for path in cases}
    for entity, _, _ in errors:
        path = path_for(entity)
        if path not in reported:
            raise ValueError(f"unexpected diagnostic path: {path}")
        reported[path].append(entity["label"])
    failures = []
    unexpected = (set(extracted) | {path for path, _, _ in routes}) - cases.keys()
    if unexpected:
        failures.append(f"unexpected extracted or routed paths: {sorted(unexpected)}")
    for path, case in cases.items():
        actual_routes = [route[1:] for route in routes.elements() if route[0] == path]
        want_route = ("markup" if case["mode"] == "template" else "plain", case["route_reason"])
        prefixes = case.get("diagnostic_prefixes", [])
        observed = Counter(next((prefix for prefix in prefixes if message.startswith(prefix)), message)
                           for message in reported[path])
        passed = (actual_routes == [want_route] and extracted[path] == int(case["upstream_syntax_valid"])
                  and observed == Counter(prefixes)
                  and digest((stage / path).read_bytes()) == case["stage_sha256"])
        print(f'{"PASS" if passed else "FAIL"} {path}')
        if not passed:
            failures.append(f"{path}: routes={actual_routes!r}, successes={extracted[path]}, "
                            f"diagnostics={reported[path]!r}")
    if failures:
        raise ValueError("\n".join(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("codeql", "build", "packages", "run"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    run = args.run.resolve()
    run.mkdir()
    build = args.build.resolve(strict=True)
    upstream, stage, database = (run / name for name in ("upstream.git", "stage", "database"))
    for directory in ("home", "tmp", "cache"):
        (run / directory).mkdir()
    shutil.copytree(args.packages, run / "cache/packages")
    env = {**os.environ, "HOME": str(run / "home"), "TMPDIR": str(run / "tmp"),
           "XDG_CACHE_HOME": str(run / "cache"), "CODEQL_UCODE_STAGED_ROOT": str(stage)}
    for key in ("GH_TOKEN", "GITHUB_TOKEN", "ACTIONS_RUNTIME_TOKEN", "ACTIONS_ID_TOKEN_REQUEST_TOKEN",
                "CODEQL_REGISTRIES_AUTH", "CODEQL_EXTERNAL_REPOSITORY_TOKEN"):
        env.pop(key, None)

    def call(label, *argv):
        started = time.monotonic()
        print(f"{label}: {list(map(str, argv))}", flush=True)
        log = run / f"{label}.stdout"
        with log.open("wb") as stream:
            result = subprocess.run(argv, env=env, cwd=build, stdout=stream, check=False)
        print(f"{label}: exit={result.returncode}, elapsed={time.monotonic() - started:.3f}s", flush=True)
        result.check_returncode()
        return log.read_bytes()

    manifest = json.loads(MANIFEST.read_bytes())
    call("upstream-init", "git", "init", "--bare", upstream)
    call("upstream-fetch", "git", "-C", upstream, "fetch", "--no-tags", "--depth=1",
         UPSTREAM, manifest["commit"])
    cases = prepare(upstream, stage, manifest, env)
    codeql = args.codeql.resolve(strict=True)
    print(call("version", codeql, "version").decode())
    common = f"--common-caches={run / 'cache'}"
    search = os.pathsep.join(str(build / path) for path in ("extractor-pack", "ql/lib", "ql/src"))
    call("database-init", codeql, "database", "init", database, "--language=ucode",
         f"--search-path={build / 'extractor-pack'}", f"--source-root={stage}", common)
    call("database-index", codeql, "database", "index-files", database, "--language=ucode",
         "--include=**/*", f"--working-dir={stage}", common)
    routing = (database / "trap/ucode/routing.json").read_bytes()
    (run / "routing.json").write_bytes(routing)
    call("database-finalize", codeql, "database", "finalize", database, common)
    rows = []
    for name in ("SuccessfullyExtractedFiles", "ExtractionErrors"):
        bqrs = run / f"{name}.bqrs"
        call(f"query-{name}", codeql, "query", "run", build / f"ql/src/diagnostics/{name}.ql",
             f"--database={database}", f"--search-path={search}", common,
             "--no-default-compilation-cache", f"--compilation-cache={run / 'cache/compile'}",
             "--threads=1", "--ram=2048", f"--output={bqrs}")
        raw = call(f"decode-{name}", codeql, "bqrs", "decode", "--format=json",
                   "--entities=id,url,string", bqrs)
        rows.append(json.loads(raw)["#select"]["tuples"])
    verify(stage, cases, json.loads(routing), *rows)


if __name__ == "__main__":
    main()
