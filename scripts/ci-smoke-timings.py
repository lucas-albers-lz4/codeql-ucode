#!/usr/bin/env python3
"""Extract rough marker intervals from a GitHub Actions job log.

Usage: gh run view RUN_ID --log > run.log
       python3 scripts/ci-smoke-timings.py run.log

The workflow currently puts the whole aggregate runner in one Actions step. This
script uses timestamped `== ... ==` banners as starts and the next banner as an
interval boundary. It does not claim that these intervals are precise script
runtimes: logs can be interleaved/delayed, scripts can invoke other smokes, and
many scripts do not emit a consistent completion marker.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

LINE = re.compile(
    r"^(?P<job>\S+)\s+.*?\s+(?P<timestamp>\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z)\s+(?P<message>.*)$"
)
BANNER = re.compile(r"^==\s*(?P<name>.+?)\s*==$")
SMOKE_NAME = re.compile(r"^(?:M3 smoke|m[34]-[a-z0-9-]*smoke\.sh)$", re.I)
PASS = re.compile(r"\b(?:passed|pass(?:ed)? successfully|smoke passed)\b", re.I)


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def extract(lines: list[str]) -> dict:
    events: list[dict] = []
    for number, raw in enumerate(lines, 1):
        match = LINE.match(raw.rstrip("\n"))
        if not match:
            continue
        message = match.group("message")
        banner = BANNER.match(message)
        if banner and SMOKE_NAME.fullmatch(banner.group("name")):
            events.append({
                "name": banner.group("name"),
                "timestamp": match.group("timestamp"),
                "line": number,
                "job": match.group("job"),
                "messages": [],
            })
        elif events and match.group("job") == events[-1]["job"]:
            events[-1]["messages"].append((match.group("timestamp"), message))

    intervals = []
    for index, event in enumerate(events):
        next_event = events[index + 1] if index + 1 < len(events) else None
        end = next_event["timestamp"] if next_event else None
        start_dt = parse_time(event["timestamp"])
        end_dt = parse_time(end) if end else None
        # A backward timestamp can occur in the Actions log stream; retain the
        # raw markers and refuse to manufacture a negative elapsed duration.
        elapsed = (end_dt - start_dt).total_seconds() if end_dt else None
        if elapsed is not None and elapsed < 0:
            elapsed = None
        messages = event["messages"]
        pass_seen = any(PASS.search(message) for _, message in messages)
        if pass_seen:
            outcome = "pass text observed (non-authoritative)"
        else:
            outcome = "unknown (no pass text observed)"
        intervals.append({
            "name": event["name"],
            "start_timestamp": event["timestamp"],
            "boundary_timestamp": end,
            "elapsed_seconds": elapsed,
            "boundary": "next banner; rough interval, not exact runtime" if end else "no later banner; incomplete",
            "outcome": outcome,
            "source_lines": [event["line"], next_event["line"] if next_event else None],
            "timestamp_order_warning": end is not None and elapsed is None,
        })
    return {
        "schema": "ci-smoke-marker-intervals/v1",
        "limitations": [
            "Marker intervals are rough boundaries from log timestamps, not guaranteed per-script wall times.",
            "The aggregate runner may invoke nested/fallback smokes; those costs can be included in another interval.",
            "A missing or inconsistent pass/fail message is reported as unknown, not inferred from the next marker.",
            "No workflow setup/build timing is included unless it has an explicit banner in the supplied log.",
        ],
        "markers_found": len(intervals),
        "intervals": intervals,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="text log from `gh run view RUN --log`")
    parser.add_argument("--run-id", help="optional Actions run ID for provenance")
    parser.add_argument("--revision", help="optional full commit SHA for provenance")
    parser.add_argument("--pretty", action="store_true", help="indent JSON output")
    args = parser.parse_args()
    try:
        lines = args.log.read_text(encoding="utf-8-sig").splitlines(keepends=True)
    except OSError as error:
        print(f"cannot read {args.log}: {error}", file=sys.stderr)
        return 2
    result = extract(lines)
    result["input_log"] = str(args.log)
    if args.run_id:
        result["run_id"] = args.run_id
    if args.revision:
        result["revision"] = args.revision
    json.dump(result, sys.stdout, indent=2 if args.pretty else None, sort_keys=True)
    sys.stdout.write("\n")
    return 0 if result["markers_found"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
