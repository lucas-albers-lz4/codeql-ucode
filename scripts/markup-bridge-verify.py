#!/usr/bin/env python3
"""Issue #182 Phase 1 markup-bridge witness verifier.

Runs the three m4 markup-bridge diagnostics against a built database and asserts
the exact per-rule witness table (positive / near-miss / negative). Bounded
syntactic association across a model-dependent interpolation boundary; not
localFlowStep, not path_found.

Usage: markup-bridge-verify.py --db DB --wt WORKTREE --qlpath SEARCH_PATH
"""
import argparse
import csv
import io
import os
import subprocess
import sys


def run_query(codeql, ql, db, qlpath, out):
    subprocess.run(
        [codeql, "query", "run", ql, "--database=" + db,
         "--search-path=" + qlpath, "--output=" + out, "--threads=1", "--ram=2048"],
        check=True, capture_output=True, text=True,
    )
    dec = subprocess.run(
        [codeql, "bqrs", "decode", out, "--format=csv", "--entities=url"],
        check=True, capture_output=True, text=True,
    )
    return list(csv.reader(io.StringIO(dec.stdout)))


def basename_line(url):
    # file:///abs/path/file.ut:1:5:1:18 -> (file.ut, 1)
    path = url.split("file://", 1)[-1]
    parts = path.rsplit(":", 4)
    fname = os.path.basename(parts[0])
    return fname, int(parts[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--wt", required=True)
    ap.add_argument("--qlpath", required=True)
    ap.add_argument("--evidence", required=True)
    ap.add_argument("--codeql", default=os.environ.get("CODEQL_BINARY", "codeql"))
    a = ap.parse_args()
    os.makedirs(a.evidence, exist_ok=True)
    m4 = os.path.join(a.wt, "ql", "src", "m4")

    sink = run_query(a.codeql, os.path.join(m4, "MarkupSubstitutionSink.ql"),
                     a.db, a.qlpath, os.path.join(a.evidence, "substitution-sink.bqrs"))
    execq = run_query(a.codeql, os.path.join(m4, "MarkupInterpolationExec.ql"),
                      a.db, a.qlpath, os.path.join(a.evidence, "interpolation-exec.bqrs"))
    inc = run_query(a.codeql, os.path.join(m4, "MarkupInconclusive.ql"),
                    a.db, a.qlpath, os.path.join(a.evidence, "markup-inconclusive.bqrs"))
    # #196 gate findings 2 & 4: per-call-site render association inventory.
    rc = run_query(a.codeql, os.path.join(m4, "MarkupRenderCalls.ql"),
                   a.db, a.qlpath, os.path.join(a.evidence, "markup-render-calls.bqrs"))

    lookup = run_query(
        a.codeql, os.path.join(m4, "MarkupIncludeLookupControl.ql"),
        a.db, a.qlpath, os.path.join(a.evidence, "markup-include-lookup.bqrs"),
    )
    lookup_rows = sorted((basename_line(url)[1], target) for url, target in lookup[1:])
    template_root = "usr/share/ucode/luci/template/"
    expected_lookup = [
        (1, template_root + "canonical-header.ut"),
        (2, "unresolved"),
        (3, template_root + "themes/test/canonical-header.ut"),
        (4, "dynamic"),
    ]
    if lookup_rows != expected_lookup:
        raise SystemExit(f"Markup include lookup mismatch: {lookup_rows!r}")

    inventory = run_query(
        a.codeql, os.path.join(m4, "LuciMarkupIncludeTargets.ql"),
        a.db, a.qlpath, os.path.join(a.evidence, "luci-markup-include-targets.bqrs"),
    )
    caller = template_root + "include-lookup-control.ut"
    inventory_rows = sorted(
        (int(line), int(column), disposition, target)
        for _, path, line, column, disposition, target in inventory[1:]
        if path == caller
    )
    expected_inventory = [
        (1, 4, "resolved", template_root + "canonical-header.ut"),
        (2, 4, "literal_unresolved", ""),
        (3, 4, "resolved", template_root + "themes/test/canonical-header.ut"),
        (4, 4, "nonliteral", ""),
    ]
    if inventory_rows != expected_inventory:
        raise SystemExit(f"LuCI include target inventory mismatch: {inventory_rows!r}")

    render_lookup = run_query(
        a.codeql, os.path.join(m4, "MarkupRenderTargetLookupControl.ql"),
        a.db, a.qlpath, os.path.join(a.evidence, "markup-render-lookup.bqrs"),
    )
    render_lookup_rows = sorted((basename_line(url)[1], target) for url, target in render_lookup[1:])
    expected_render_lookup = [*expected_lookup, (5, "unresolved")]
    if render_lookup_rows != expected_render_lookup:
        raise SystemExit(f"Markup render lookup mismatch: {render_lookup_rows!r}")

    # sinks: (basename, line, via, strength)
    sinks = set()
    for row in sink[1:]:
        fname, line = basename_line(row[0])
        msg = row[1]
        via = msg.split("[", 1)[1].split("]", 1)[0]
        strength = msg.split("(", 1)[1].split(")", 1)[0]
        sinks.add((fname, line, via, strength))

    expected_sinks = {
        ("positive.ut", 1, "render", "raw"),                       # POSITIVE
        ("partial.ut", 1, "render", "partial-entityencode"),       # D2 partial
        ("striptags.ut", 1, "render", "striptags-not-barrier"),    # D2 not barrier
        ("exec.ut", 1, "render", "raw"),                           # exec source template
        ("child.ut", 1, "include", "raw"),                         # D4 include join
        # Nested sanitizer chains: recursive unwrap; strength = OUTERMOST call (D2).
        ("nested.ut", 1, "render", "partial-entityencode"),        # entityencode(striptags(x))
        ("nested_rev.ut", 1, "render", "striptags-not-barrier"),   # striptags(entityencode(x))
        # --- #194 M1a new-rule witnesses (existing rows above unchanged) ---
        ("r1pos.ut", 1, "render", "raw"),                          # R1 extensionless install-layout path
        ("r1child.ut", 1, "include", "raw"),                       # R1 extensionless include + shorthand join
        ("r2pos.ut", 1, "render", "raw"),                          # R2 cross-file runtime.render dispatch
        ("r3arrow.ut", 1, "render", "raw"),                        # method-identity form (a) arrow call:
        ("r3assign.ut", 1, "render", "raw"),                       # method-identity form (b) methods.<name> table
        # --- #196 gate finding 1: LIKE-wildcard escape regression ---
        # Literal paths containing `%`/`_` resolve ONLY their literal root.
        ("w%ld_head.ut", 1, "render", "raw"),                      # single-component literal positive
        ("head.ut", 1, "render", "raw"),                           # multi-component install-layout positive (escaped matcher only)
        ("r2sib.ut", 1, "render", "raw"),                          # #196 finding 6: same-callback join positive (r2sib.uc:14)
        ("w%ld_inc.ut", 1, "include", "raw"),                      # include-side literal positive
    }
    # NEAR-MISS barrier (entityencode true, incl. nested chain behind an
    # outermost attribute-safe barrier) and NEGATIVE constant must be absent;
    # dynamic include child must be absent (inconclusive path joins nothing).
    forbidden = {
        "barrier.ut", "negative.ut", "child_dyn.ut", "nested_barrier.ut",
        # #194 near-miss (barrier) / negative (constant) controls per new rule:
        "r1barrier.ut", "r1neg.ut",
        "r2barrier.ut", "r2neg.ut",
        "r2scope.ut",  # #196 gate finding 2: cross-function scope near-miss template (no sink)
        "r3barrier.ut", "r3neg.ut",
        # #196 gate finding 1: near-miss siblings the UNESCAPED `%`/`_` wildcards
        # previously false-matched. After likeEscape they resolve nothing (new negatives).
        "wXldYhead.ut", "wXldYinc.ut",
    }
    present_files = {s[0] for s in sinks}

    execs = set()
    for row in execq[1:]:
        fname, line = basename_line(row[0])
        execs.add((fname, line))
    expected_execs = {("exec.ut", 1)}

    inconclusive = set()
    for row in inc[1:]:
        kind = row[0]
        floc = row[1]
        fname = floc.rsplit(":", 1)[0]
        inconclusive.add((kind, fname))
    expected_inconclusive = {
        ("inconclusive-render-path", "dynamic.uc"),
        ("inconclusive-include-path", "parent_dyn.ut"),
        ("inconclusive-include-path", "include-lookup-control.ut"),
        # #194: the R2 runtime mirror's loadfile(path, ...) has a dynamic formal
        # path (faithful to runtime.uc:75) -> inconclusive render path.
        ("inconclusive-render-path", "r2runtime.uc"),
        # #196 gate finding 3: dynamic path ACTUAL at a real runtime.render entry
        # site (dispatcher.uc:953/:960 shape) -> inconclusive render path.
        ("inconclusive-render-path", "r2dyn.uc"),
        ("inconclusive-render-path", "dispatcher.uc"),
    }

    failures = []
    if sinks != expected_sinks:
        failures.append(f"sinks mismatch:\n  got={sorted(sinks)}\n  exp={sorted(expected_sinks)}")
    if present_files & forbidden:
        failures.append(f"forbidden files present: {sorted(present_files & forbidden)}")
    if execs != expected_execs:
        failures.append(f"exec mismatch: got={sorted(execs)} exp={sorted(expected_execs)}")
    if inconclusive != expected_inconclusive:
        failures.append(f"inconclusive mismatch: got={sorted(inconclusive)} exp={sorted(expected_inconclusive)}")

    # Render-call inventory: (basename, line) per admitted renderCall site.
    render_calls = set()
    for row in rc[1:]:
        if row:
            render_calls.add(basename_line(row[0]))
    rc_files = {f for f, _ in render_calls}
    # Finding 2: a scope bound in one function must not join a render call in a
    # sibling function -> r2scope.uc admits NO render call.
    if "r2scope.uc" in rc_files:
        failures.append("method-scoping near-miss r2scope.uc produced a renderCall row "
                        "(cross-function scope joined)")
    # Finding 4: shape A direct call (r2dispatch.uc:7) and shape B wrapper calls
    # (r2runtime.uc:12 render(...), :14 call(...)) each independently present, so a
    # regression that kills wrapperCall fails even though shape A still yields the
    # shared r2pos.ut sink.
    shape_a = ("r2dispatch.uc", 7)
    shape_b = {("r2runtime.uc", 12), ("r2runtime.uc", 14)}
    if shape_a not in render_calls:
        failures.append(f"R2 shape A (direct runtime.render) witness missing: {shape_a}")
    missing_b = shape_b - render_calls
    if missing_b:
        failures.append(f"R2 shape B (wrapper) witnesses missing: {sorted(missing_b)} "
                        "(wrapperCall regression?)")
    # Finding 6: same-callback scope+render joins (line 14) while the sibling-
    # callback twin (line 19) must NOT: nearest-enclosing-function, not shared
    # ancestor. Positive first so the negative can never pass by unresolvability.
    if ("r2sib.uc", 14) not in render_calls:
        failures.append("finding-6 positive r2sib.uc:14 (same-callback scope join) "
                        "missing — join machinery broken")
    if ("r2sib.uc", 19) in render_calls:
        failures.append("finding-6 near-miss r2sib.uc:19 produced a renderCall row "
                        "(sibling-callback scope joined via shared-ancestor semantics)")

    print("=== witness table ===")
    for s in sorted(sinks):
        print(f"  sink {s[0]}:{s[1]} [{s[2]}] {s[3]}")
    for e in sorted(execs):
        print(f"  exec {e[0]}:{e[1]}")
    for i in sorted(inconclusive):
        print(f"  {i[0]} {i[1]}")
    print(f"  absent (barrier/negative/dynamic-include): {sorted(forbidden - present_files)}")

    if failures:
        print("FAIL")
        for f in failures:
            print(f)
        sys.exit(1)
    print("PASS: 3/3 core witnesses (positive=positive.ut, near-miss=barrier.ut+dynamic.uc, "
          "negative=negative.ut) plus D2/D4/exec/inconclusive controls; "
          "#194 R1/R2/method-identity 3/3 witnesses (r1pos/r2pos/r3arrow+r3assign positive, "
          "r1/r2/r3 barrier near-miss, r1/r2/r3 neg negative) + R1 shorthand include + "
          "r2runtime dynamic-path inconclusive")


if __name__ == "__main__":
    main()
