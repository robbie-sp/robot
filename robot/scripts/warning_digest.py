#!/usr/bin/env python3
"""Scan robot interaction log file(s) for warning outcomes in a trailing window.

Usage:
    python3 warning_digest.py <log.jsonl> [<log.jsonl> ...] --since-days 7

Reads one or more already-downloaded robot-log-<YYYY-MM>.jsonl files (JSON
Lines, one entry per line per robot/logging.md), keeps entries whose
timestamp falls within the last --since-days days and whose outcome starts
with "warning:", and prints a formatted digest to stdout. Prints nothing
(empty stdout) if there are no matching entries.

Malformed lines are skipped and noted on stderr; they never leak into the
digest that gets sent to Rob.
"""

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone


def parse_timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def load_entries(paths):
    entries = []
    for path in paths:
        with open(path, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError as e:
                    print(f"skipping malformed line {path}:{line_num}: {e}", file=sys.stderr)
                    continue
                entries.append(entry)
    return entries


def label_for(entry):
    domain = entry.get("domain")
    if domain:
        return domain
    skills = entry.get("skills") or []
    if skills:
        return skills[-1]
    return "robot"


def main():
    # Force UTF-8 stdout regardless of platform locale (e.g. Windows cp1252
    # consoles can't otherwise encode the U+26A0 warning sign below).
    sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+", help="Path(s) to robot-log-*.jsonl files")
    parser.add_argument("--since-days", type=int, default=7, help="Lookback window in days (default: 7)")
    args = parser.parse_args()

    cutoff = datetime.now(timezone.utc) - timedelta(days=args.since_days)

    warnings = []
    for entry in load_entries(args.logs):
        timestamp_raw = entry.get("timestamp")
        outcome = entry.get("outcome", "")
        if not timestamp_raw or not outcome.startswith("warning:"):
            continue
        try:
            timestamp = parse_timestamp(timestamp_raw)
        except ValueError as e:
            print(f"skipping entry with unparseable timestamp {timestamp_raw!r}: {e}", file=sys.stderr)
            continue
        if timestamp < cutoff:
            continue
        detail = outcome[len("warning:"):].strip()
        warnings.append((timestamp, label_for(entry), detail))

    if not warnings:
        return 0

    warnings.sort(key=lambda w: w[0])

    lines = [f"⚠️ {len(warnings)} warning{'s' if len(warnings) != 1 else ''} this week:"]
    for _, label, detail in warnings:
        lines.append(f"- {label}: {detail}")

    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
