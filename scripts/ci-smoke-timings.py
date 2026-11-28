#!/usr/bin/env python3
"""Extract rough marker intervals from a GitHub Actions job log.

Usage: gh run view RUN_ID --log > run.log
       python3 scripts/ci-smoke-timings.py run.log

The workflow currently puts the whole aggregate runner in one Actions step. This
script groups records by the job and step labels rendered in the Actions log,
then uses timestamped `== ... ==` banners and the next smoke banner in that
rendered group as an interval boundary. `UNKNOWN STEP` is only a rendered label;
it cannot establish the actual step identity. Intervals are rough: scripts can
invoke other smokes, and many scripts do not emit a consistent completion marker.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

TIMESTAMPED_MESSAGE = re.compile(
    r"^(?P<timestamp>\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z)\s+(?P<message>.*)$"
)
BANNER = re.compile(r"^==\s*(?P<name>.+?)\s*==$")
SMOKE_NAME = re.compile(r"^(?:M3 smoke|Markup .+ smoke|m[34]-[a-z0-9-]*smoke\.sh)$", re.I)
PASS = re.compile(r"\b(?:passed|pass(?:ed)? successfully|smoke passed)\b", re.I)


def parse_time(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, OverflowError):
        return None


def extract(lines: list[str]) -> dict:
    stream_events: dict[tuple[str, str], list[dict]] = {}
    active_event: dict[tuple[str, str], dict] = {}
    unparsed_lines = 0
    for number, raw in enumerate(lines, 1):
        fields = raw.rstrip("\r\n").split("\t", 2)
        if len(fields) != 3:
            unparsed_lines += 1
            continue
        job, step, timestamped_message = fields
        job = job.lstrip("\ufeff")
        timestamped_message = timestamped_message.lstrip("\ufeff")
        match = TIMESTAMPED_MESSAGE.match(timestamped_message)
        if not match:
            unparsed_lines += 1
            continue
        stream = (job, step)
        message = match.group("message")
        banner = BANNER.match(message)
        if banner and SMOKE_NAME.fullmatch(banner.group("name")):
            event = {
                "name": banner.group("name"),
                "timestamp": match.group("timestamp"),
                "line": number,
                "job": job,
                "step": step,
                "messages": [],
            }
            stream_events.setdefault(stream, []).append(event)
            active_event[stream] = event
        elif stream in active_event:
            active_event[stream]["messages"].append((match.group("timestamp"), message))

    intervals = []
    for stream, stream_items in stream_events.items():
        for index, event in enumerate(stream_items):
            next_event = stream_items[index + 1] if index + 1 < len(stream_items) else None
            end = next_event["timestamp"] if next_event else None
            start_dt = parse_time(event["timestamp"])
            end_dt = parse_time(end) if end else None
            # A backward timestamp can occur in the Actions log stream; retain
            # both raw markers and refuse to manufacture a negative duration.
            elapsed = (end_dt - start_dt).total_seconds() if end_dt and start_dt else None
            if elapsed is not None and elapsed < 0:
                elapsed = None
            pass_seen = any(PASS.search(message) for _, message in event["messages"])
            outcome = "pass text observed (non-authoritative)" if pass_seen else "unknown (no pass text observed)"
            intervals.append({
                "name": event["name"],
                "rendered_job_label": stream[0],
                "rendered_step_label": stream[1],
                "step_label_available": bool(stream[1].strip()) and stream[1].strip().upper() != "UNKNOWN STEP",
                "start_timestamp": event["timestamp"],
                "boundary_timestamp": end,
                "elapsed_seconds": elapsed,
                "boundary": "next smoke banner in same rendered job/step labels; rough interval, not exact runtime" if end else "no later smoke banner in same rendered job/step labels; incomplete",
                "outcome": outcome,
                "source_lines": [event["line"], next_event["line"] if next_event else None],
                "timestamp_order_warning": start_dt is not None and end_dt is not None and end_dt < start_dt,
                "timestamp_parse_warning": start_dt is None or (end is not None and end_dt is None),
            })
    intervals.sort(key=lambda event: event["source_lines"][0])
    return {
        "schema": "ci-smoke-marker-intervals/v1",
        "limitations": [
            "Records are grouped by rendered Actions job/step labels; `UNKNOWN STEP` does not establish actual step identity.",
            "Marker intervals are rough boundaries from log timestamps, not guaranteed per-script wall times.",
            "The aggregate runner may invoke nested/fallback smokes; those costs can be included in another interval.",
            "A missing or inconsistent pass/fail message is reported as unknown, not inferred from the next marker.",
            "No workflow setup/build timing is included unless it has an explicit banner in the supplied log.",
        ],
        "markers_found": len(intervals),
        "unparsed_lines": unparsed_lines,
        "intervals": intervals,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="text log from `gh run view RUN --log`")
    parser.add_argument("--run-id", help="optional Actions run ID for provenance")
    parser.add_argument("--run-head-sha", help="caller-supplied Actions run head SHA; not verified")
    parser.add_argument("--checkout-sha", help="caller-supplied checkout SHA from the log; not verified")
    parser.add_argument("--pretty", action="store_true", help="indent JSON output")
    args = parser.parse_args()
    try:
        log_bytes = args.log.read_bytes()
        lines = log_bytes.decode("utf-8-sig").splitlines(keepends=True)
    except OSError as error:
        print(f"cannot read input log {args.log.name}: {error.strerror or 'I/O error'}", file=sys.stderr)
        return 2
    except UnicodeError as error:
        print(f"input log {args.log.name} is not valid UTF-8: {error}", file=sys.stderr)
        return 2
    result = extract(lines)
    result["input_log_name"] = args.log.name
    result["input_log_sha256"] = hashlib.sha256(log_bytes).hexdigest()
    result["revision_inputs_are_unverified"] = True
    if args.run_id:
        result["run_id"] = args.run_id
    if args.run_head_sha:
        result["actions_run_head_sha_unverified"] = args.run_head_sha
    if args.checkout_sha:
        result["checkout_sha_unverified"] = args.checkout_sha
    json.dump(result, sys.stdout, indent=2 if args.pretty else None, sort_keys=True)
    sys.stdout.write("\n")
    return 0 if result["markers_found"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
