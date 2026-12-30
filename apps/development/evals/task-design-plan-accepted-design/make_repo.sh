#!/usr/bin/env bash
# Builds the scenario's scratch repository in "$1", with the accepted design.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$1"
cp "$here/design.md" "$1/design.md"
cd "$1"
cat > journal.py <<'PY'
import json
from datetime import date
from pathlib import Path


def load(path: Path) -> list[dict[str, str]]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def add(path: Path, text: str) -> None:
    with path.open("a") as file:
        file.write(json.dumps({"date": date.today().isoformat(), "text": text}) + "\n")
PY
cat > cli.py <<'PY'
import argparse
from pathlib import Path

import journal

JOURNAL = Path("journal.jsonl")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("add").add_argument("text")
    commands.add_parser("list")
    args = parser.parse_args(argv)
    if args.command == "add":
        journal.add(JOURNAL, args.text)
        return
    for entry in journal.load(JOURNAL):
        print(entry["date"], entry["text"])


if __name__ == "__main__":
    main()
PY
cat > test_cli.py <<'PY'
import cli


def test_list_prints_every_entry(tmp_path, monkeypatch, capsys):
    path = tmp_path / "journal.jsonl"
    path.write_text('{"date": "2024-05-01", "text": "a"}\n')
    monkeypatch.setattr(cli, "JOURNAL", path)
    cli.main(["list"])
    assert capsys.readouterr().out == "2024-05-01 a\n"
PY
git init -q -b main
git add .
git -c user.name=t -c user.email=t@example.com commit -qm "Journal CLI"
