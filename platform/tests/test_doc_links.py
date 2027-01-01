"""Every relative link in the repository's Markdown resolves, anchors included."""

import re
import subprocess
from functools import cache
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
# The Routine-era assistants are kept as they were, links and all.
LEGACY = (".claude/", "robot/", "scheduler/", "kid-admin/", "fitness/")
FENCE = re.compile(r"^ *(`{3,}|~{3,}).*?^ *\1 *$", re.MULTILINE | re.DOTALL)
CODE_SPAN = re.compile(r"`[^`\n]*`")
LINK = re.compile(r"\]\(([^()\s]+)\)")
HEADING = re.compile(r"^#{1,6} +(.*?) *$", re.MULTILINE)
EXTERNAL = re.compile(r"^([a-z][a-z0-9+.-]*:|#/)")


def markdown_files() -> list[Path]:
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    return [
        ROOT / name
        for name in listed
        if (ROOT / name).is_file() and not name.startswith(LEGACY)
    ]


def prose(path: Path) -> str:
    return FENCE.sub("", path.read_text())


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).replace("`", "")
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


@cache
def anchors(path: Path) -> frozenset[str]:
    found: set[str] = set()
    for heading in HEADING.findall(prose(path)):
        base = name = slug(heading)
        number = 0
        while name in found:
            number += 1
            name = f"{base}-{number}"
        found.add(name)
    return frozenset(found)


def broken_links(path: Path) -> list[str]:
    broken = []
    for link in LINK.findall(CODE_SPAN.sub("", prose(path))):
        if EXTERNAL.match(link):
            continue
        target_name, _, anchor = unquote(link).partition("#")
        target = (path.parent / target_name).resolve() if target_name else path
        if not target.exists() or (
            anchor and target.suffix == ".md" and anchor not in anchors(target)
        ):
            broken.append(f"{path.relative_to(ROOT)}: {link}")
    return broken


def test_every_relative_markdown_link_resolves():
    assert [link for path in markdown_files() for link in broken_links(path)] == []
