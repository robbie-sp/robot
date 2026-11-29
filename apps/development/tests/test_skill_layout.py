"""Layout check for Development Skills and the pi settings that load them.

Pi silently skips a Skill whose name differs from its directory or that has
no description, so those cases fail here instead.
"""

import json
import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
SKILLS = REPO / "apps" / "development" / "skills"
SETTINGS = REPO / ".pi" / "settings.json"

NAME_RULE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_NAME = 64
MAX_DESCRIPTION = 1024


def skill_problems(skills_dir: Path) -> list[str]:
    problems: list[str] = []
    for directory in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
        label = directory.name
        skill_file = directory / "SKILL.md"
        if not skill_file.is_file():
            problems.append(f"{label}: no SKILL.md")
            continue
        text = skill_file.read_text()
        match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
        if not match:
            problems.append(f"{label}: no frontmatter")
            continue
        try:
            meta = yaml.safe_load(match.group(1))
        except yaml.YAMLError as exc:
            problems.append(f"{label}: frontmatter does not parse ({exc})")
            continue
        if not isinstance(meta, dict):
            problems.append(f"{label}: frontmatter is not a mapping")
            continue
        name = meta.get("name")
        if name != directory.name:
            problems.append(f"{label}: name {name!r} differs from directory")
        valid = (
            isinstance(name, str) and NAME_RULE.match(name) and len(name) <= MAX_NAME
        )
        if not valid:
            problems.append(f"{label}: invalid name {name!r}")
        description = meta.get("description")
        if not isinstance(description, str) or not description.strip():
            problems.append(f"{label}: description missing")
        elif len(description) > MAX_DESCRIPTION:
            problems.append(f"{label}: description over {MAX_DESCRIPTION} characters")
    return problems


def test_repository_skills_are_well_formed():
    assert skill_problems(SKILLS) == []


def test_settings_point_at_existing_skill_directories():
    settings = json.loads(SETTINGS.read_text())
    paths = settings["skills"]
    assert paths
    for entry in paths:
        assert (SETTINGS.parent / entry).resolve().is_dir(), entry
    assert (SETTINGS.parent / paths[0]).resolve() == SKILLS.resolve()


def test_checker_rejects_bad_skills(tmp_path):
    wrong = tmp_path / "right-name"
    wrong.mkdir()
    (wrong / "SKILL.md").write_text("---\nname: other\ndescription: x\n---\n")
    nodesc = tmp_path / "no-desc"
    nodesc.mkdir()
    (nodesc / "SKILL.md").write_text("---\nname: no-desc\n---\n")
    nofile = tmp_path / "empty"
    nofile.mkdir()
    problems = skill_problems(tmp_path)
    assert any("right-name: name" in p for p in problems)
    assert any("no-desc: description missing" in p for p in problems)
    assert any("empty: no SKILL.md" in p for p in problems)
