import re
from pathlib import Path

PLATFORM = Path(__file__).resolve().parents[1]
CORE = PLATFORM / "core"
GITHUB_TOOL = CORE / "tools" / "github"
UI_SRC = PLATFORM / "ui" / "src"

CORE_TERMS = re.compile(
    r"\b(slug|branch|base_branch|cleanup|verdict|validate_failures|pr_number|pr_url"
    r"|repos|development|noticeboard)\b|DEV_"
)
UI_TERMS = re.compile(r"\b(pr_url|pr_number|branch|repo)\b")


def matches(paths, pattern):
    """List each match of `pattern` in `paths` as `file:line: match`."""
    return [
        f"{path.relative_to(PLATFORM)}:{number}: {match.group(0)}"
        for path in paths
        for number, line in enumerate(path.read_text().splitlines(), start=1)
        for match in pattern.finditer(line)
    ]


def test_core_holds_no_app_terms():
    paths = sorted(p for p in CORE.rglob("*.py") if GITHUB_TOOL not in p.parents)
    assert paths
    assert matches(paths, CORE_TERMS) == []


def test_ui_holds_no_app_terms():
    paths = sorted([*UI_SRC.rglob("*.ts"), *UI_SRC.rglob("*.tsx")])
    assert paths
    assert matches(paths, UI_TERMS) == []
