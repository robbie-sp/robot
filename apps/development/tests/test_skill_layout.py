"""Layout check for Development Skills and the pi settings that load them.

Pi silently skips a Skill whose name differs from its directory or that has
no description, so those cases fail here instead.
"""

import json
import re
from pathlib import Path

import yaml

from development.steps import PROMPTS_DIR, STEP_SKILLS, step_skills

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


LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def slug(heading: str) -> str:
    text = re.sub(r"[^\w\s-]", "", heading.strip().lower())
    return text.replace(" ", "-")


def anchors(path: Path) -> set[str]:
    return {
        slug(m.group(1))
        for m in re.finditer(r"^#+\s+(.*)$", path.read_text(), re.MULTILINE)
    }


def link_problems(skills_dir: Path) -> list[str]:
    problems: list[str] = []
    for skill_file in sorted(skills_dir.glob("*/SKILL.md")):
        for target in LINK.findall(skill_file.read_text()):
            if re.match(r"^[a-z]+:", target):
                continue
            file_part, _, anchor = target.partition("#")
            resolved = (skill_file.parent / file_part).resolve()
            label = f"{skill_file.parent.name}: {target}"
            if not resolved.is_file():
                problems.append(f"{label}: file missing")
            elif anchor and anchor not in anchors(resolved):
                problems.append(f"{label}: heading missing")
    return problems


def test_skill_links_resolve():
    assert link_problems(SKILLS) == []


def test_link_checker_rejects_bad_links(tmp_path):
    skill = tmp_path / "bad"
    skill.mkdir()
    (skill / "doc.md").write_text("# Real heading\n")
    (skill / "SKILL.md").write_text(
        "[a](gone.md) [b](doc.md#nope) [c](doc.md#real-heading)\n"
    )
    problems = link_problems(tmp_path)
    assert len(problems) == 2
    assert any("gone.md: file missing" in p for p in problems)
    assert any("doc.md#nope: heading missing" in p for p in problems)


CHECK_PIPED_OR_CHAINED = re.compile(
    r"`[^`\n]*platform/check[^`\n]*(\||;|&&)[^`\n]*`"  # inline code
    r"|^\s*(\$ )?platform/check[^\n]*(\||;|&&)"  # fenced line
)


def check_rule_problems(skills_dir: Path) -> list[str]:
    """Only `verification` may state how the check runs; others must not contradict."""
    problems: list[str] = []
    for skill_file in sorted(skills_dir.glob("*/SKILL.md")):
        if skill_file.parent.name == "verification":
            continue
        problems.extend(
            f"{skill_file.parent.name}: {line.strip()}"
            for line in skill_file.read_text().splitlines()
            if CHECK_PIPED_OR_CHAINED.search(line)
        )
    return problems


def test_only_verification_may_show_a_piped_or_chained_check():
    assert check_rule_problems(SKILLS) == []


def test_check_rule_rejects_piped_and_chained_examples(tmp_path):
    for name, line in {
        "piped": "Run `platform/check 2>&1 | tail -8`",
        "semi": "Run `platform/check; grep x y`",
        "and": "Run `platform/check && echo ok`",
        "or": "Run `platform/check || true`",
    }.items():
        (tmp_path / name).mkdir()
        (tmp_path / name / "SKILL.md").write_text(f"---\nname: {name}\n---\n{line}\n")
    (tmp_path / "fine").mkdir()
    (tmp_path / "fine" / "SKILL.md").write_text("Run `platform/check` alone\n")
    problems = check_rule_problems(tmp_path)
    assert len(problems) == 4
    assert not any(p.startswith("fine") for p in problems)


# The Skill names the Skills use when referring to one another. A name here
# that is not a directory is a reference that sends an agent nowhere.
SKILL_NAMES = frozenset(
    {
        "giving-review",
        "receiving-review",
        "code-standards",
        "document-standards",
        "test-first",
        "verification",
        "judgement",
        "debugging",
        "pull-request",
        "skill-writing",
        "design-writing",
        "plan-writing",
        "visual-design",
        "correctness",
        "security",
        "architecture",
        "ui-verification",
        "scouting",
    }
)
BACKTICKED = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)*)`")


def test_every_prompt_kind_has_a_skill_list():
    prompts = {path.stem for path in PROMPTS_DIR.glob("*.md")} - {"common"}
    assert set(STEP_SKILLS) == prompts


def test_each_list_names_existing_skills_once():
    for kind, names in STEP_SKILLS.items():
        assert len(names) == len(set(names)), kind
        assert [path.name for path in step_skills(kind)] == names


def test_each_list_holds_the_step_skill_its_prompt_names():
    for kind, names in STEP_SKILLS.items():
        prompt = (PROMPTS_DIR / f"{kind}.md").read_text()
        step_skill = re.search(r"Load the `([a-z-]+)` Skill first", prompt)
        assert step_skill, kind
        assert step_skill.group(1) in names, kind


def named_skills(skill: str) -> set[str]:
    """Return the other Skills `skill`'s text names."""
    existing = {p.name for p in SKILLS.iterdir() if p.is_dir()}
    text = (SKILLS / skill / "SKILL.md").read_text()
    return (set(BACKTICKED.findall(text)) & existing) - {skill}


# Backticked words that are a Skill's name but mean something else there:
# `execute` is a Manager's move and `validate` is a Step.
NOT_A_SKILL_REFERENCE = {"manage": {"execute"}, "execute": {"validate"}}


def test_a_step_skill_names_no_skill_its_session_lacks():
    for kind, names in STEP_SKILLS.items():
        step_skill = names[0]
        named = named_skills(step_skill) - NOT_A_SKILL_REFERENCE.get(step_skill, set())
        assert named <= set(names), (kind, named - set(names))


def test_a_planning_list_holds_every_skill_the_design_lenses_name():
    named = (
        named_skills("architecture")
        | named_skills("security")
        | named_skills("test-first")
    )
    for kind in ("design", "plan", "project-design"):
        assert named <= set(STEP_SKILLS[kind]), (kind, named - set(STEP_SKILLS[kind]))


def test_every_skill_is_in_some_list():
    """A Skill no list names is offered to no Step."""
    listed = {name for names in STEP_SKILLS.values() for name in names}
    assert listed == {p.name for p in SKILLS.iterdir() if p.is_dir()}


def test_a_skill_refers_only_to_skills_that_exist():
    """A Skill naming a Skill that does not exist sends the agent nowhere."""
    existing = {p.name for p in SKILLS.iterdir() if p.is_dir()}
    assert existing | {"visual-design"} >= SKILL_NAMES
    referenced = {
        f"{skill_file.parent.name}: {name}"
        for skill_file in sorted(SKILLS.glob("*/SKILL.md"))
        for name in BACKTICKED.findall(skill_file.read_text())
        if name in SKILL_NAMES and name not in existing
    }
    assert referenced == set()


GIVING_REVIEW = (SKILLS / "giving-review" / "SKILL.md").read_text()
LENS_SKILLS = (
    "correctness",
    "security",
    "architecture",
    "test-first",
    "code-standards",
    "document-standards",
)


def test_giving_review_holds_the_three_modes():
    for mode in ("Light", "Deep", "Self-review"):
        assert mode in GIVING_REVIEW, mode


def test_giving_review_holds_the_procedure_in_order():
    """Design §5.2's steps, each findable and in order."""
    steps = (
        "Gather the inputs",
        "Run the check once",
        "Choose the lenses",
        "Read the diff yourself, through the intent lens",
        "Run each chosen lens",
        "Refute every candidate",
        "Sort each survivor",
        "Raise nothing the ledger settled",
        "Give the verdict and the report",
    )
    found = [GIVING_REVIEW.index(step) for step in steps]
    assert found == sorted(found)


def test_giving_review_names_every_lens_skill_and_the_steer_flag():
    for name in LENS_SKILLS:
        assert f"`{name}`" in GIVING_REVIEW, name
    assert "steer" in GIVING_REVIEW
    assert "subagent" in GIVING_REVIEW
    # The fallback when no subagent tool is present (design §8).
    assert "one pass per lens" in GIVING_REVIEW


def test_every_lens_skill_has_the_three_lens_sections():
    for name in LENS_SKILLS:
        text = (SKILLS / name / "SKILL.md").read_text()
        for heading in ("What to look for", "Known pitfalls", "Do not report"):
            assert f"# {heading}" in text, (name, heading)
        pitfalls = text.split("Known pitfalls", 1)[1].split("Do not report", 1)[0]
        assert "None recorded." in pitfalls or "\n- **" in pitfalls, name


def test_receiving_review_holds_answering_only():
    text = (SKILLS / "receiving-review" / "SKILL.md").read_text()
    for disposition in ("fixed", "already_true", "rejected", "flagged"):
        assert f"`{disposition}`" in text, disposition
    assert "One answer per item" in text
    # It says how to answer a review, not how to give one.
    assert "Refute every candidate" not in text
    assert "verdict" not in text


def test_pull_request_skill_requires_the_skill_change_table():
    text = (SKILLS / "pull-request" / "SKILL.md").read_text()
    for column in ("Scenario", "Baseline", "With change", "Runs"):
        assert column in text
