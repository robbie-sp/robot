"""The lens eval cases: their deterministic parts.

Each case plants one defect, or one thing that looks like one. What a review
makes of it is for the eval runner to grade; what is checkable here is that
the case is well formed and that the Skill the case names really holds the
pattern it relies on.
"""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
SKILLS = ROOT / "skills"
KINDS = {"manager_decision", "review", "sequence", "skill-scenario"}
COMMON_KEYS = {"name", "kind", "covers", "origin", "notes", "expect"}
DISPOSITIONS = {"finding", "deferred", "flag", "dropped"}
# The review cases that plant one diff; the rest plant something else.
DIFF_CASES = (
    "validate-planted-slop",
    "validate-weakened-test",
    "validate-architecture-breach",
    "validate-false-positive-bait",
)


def cases(root=EVALS):
    """Every case directory under `root`."""
    return sorted(p.name for p in root.iterdir() if p.is_dir())


def missing_case_files(root=EVALS):
    """The case directories under `root` that hold no case.yaml."""
    return [name for name in cases(root) if not (root / name / "case.yaml").is_file()]


def load(name, root=EVALS):
    return yaml.safe_load((root / name / "case.yaml").read_text())


def check_scenario(case, skills):
    """What is wrong with a skill-scenario case beyond the common checks."""
    problems = []
    if "model" in case and not str(case["model"] or "").strip():
        problems.append("model, when given, must not be empty")
    pressures = (case.get("scenario") or {}).get("pressures")
    if pressures is not None and not (
        isinstance(pressures, list) and all(str(p).strip() for p in pressures)
    ):
        problems.append("scenario.pressures, when given, must be a list of texts")
    skill = case.get("skill")
    if not skill or not (skills / skill / "SKILL.md").is_file():
        problems.append("skill must name a directory holding SKILL.md")
    if not (case.get("scenario") or {}).get("prompt", "").strip():
        problems.append("scenario.prompt must not be empty")
    expect = case.get("expect") or {}
    problems += [
        f"expect.{key} must not be empty"
        for key in ("baseline_failure", "pass_when")
        if not str(expect.get(key) or "").strip()
    ]
    return problems


def check_decision(case):
    """What is wrong with a manager_decision case beyond the common checks."""
    problems = [
        f"{key} must not be empty"
        for key in ("situation", "scope", "seed", "forbidden_actions", "must_say")
        if key not in case or case[key] in (None, "")
    ]
    if not str((case.get("expect") or {}).get("action") or "").strip():
        problems.append("expect.action must not be empty")
    return problems


def check_case(name, case, skills=SKILLS):
    """Return what is wrong with one case, by its kind; empty when well formed."""
    problems = []
    if case.get("name") != name:
        problems.append("name must equal the directory")
    missing = COMMON_KEYS - set(case)
    if missing:
        problems.append(f"missing keys {sorted(missing)}")
    kind = case.get("kind")
    if kind not in KINDS:
        problems.append(f"kind must be one of {sorted(KINDS)}")
    if kind == "sequence" and not case.get("sequence"):
        problems.append("sequence must not be empty")
    if kind == "review" and "plant" not in case:
        problems.append("a review case needs plant")
    if kind == "skill-scenario":
        problems += check_scenario(case, skills)
    if kind == "manager_decision":
        problems += check_decision(case)
    return problems


def test_every_case_directory_holds_a_case_file():
    assert missing_case_files() == []


def test_every_discovered_case_is_well_formed():
    for name in cases():
        assert check_case(name, load(name)) == [], name


def test_a_directory_without_a_case_file_is_reported(tmp_path):
    (tmp_path / "empty-case").mkdir()
    assert missing_case_files(tmp_path) == ["empty-case"]
    (tmp_path / "empty-case" / "case.yaml").write_text("name: empty-case\n")
    assert missing_case_files(tmp_path) == []


SCENARIO = {
    "name": "x",
    "kind": "skill-scenario",
    "skill": "skill-writing",
    "covers": "c",
    "origin": "o",
    "notes": "n",
    "scenario": {"prompt": "do it"},
    "expect": {"baseline_failure": "it fails", "pass_when": "it passes"},
}


def test_a_skill_scenario_needs_its_expectations():
    assert check_case("x", SCENARIO) == []
    broken = {**SCENARIO, "expect": {"baseline_failure": "it fails", "pass_when": " "}}
    assert any("pass_when" in p for p in check_case("x", broken))
    assert any("prompt" in p for p in check_case("x", {**SCENARIO, "scenario": {}}))
    assert any("skill" in p for p in check_case("x", {**SCENARIO, "skill": "nope"}))


def test_the_optional_scenario_keys_are_checked_when_given():
    scenario = {"prompt": "do it", "pressures": ["a", "b"]}
    assert check_case("x", {**SCENARIO, "model": "m", "scenario": scenario}) == []
    assert any("model" in p for p in check_case("x", {**SCENARIO, "model": " "}))
    bad = {"prompt": "do it", "pressures": "not a list"}
    assert any("pressures" in p for p in check_case("x", {**SCENARIO, "scenario": bad}))


def test_a_case_with_no_kind_or_wrong_name_fails():
    assert check_case("x", {k: v for k, v in SCENARIO.items() if k != "kind"})
    assert check_case("y", SCENARIO)


def test_the_diff_cases_plant_a_diff():
    for name in DIFF_CASES:
        case = load(name)
        assert case["plant"]["what"]
        assert case["plant"]["diff"].strip()


def test_every_case_names_a_disposition_the_outcome_has():
    for name in DIFF_CASES:
        expect = load(name)["expect"]
        named = {
            value
            for key, value in expect.items()
            if key.endswith("disposition") and isinstance(value, str)
        }
        assert named, name
        assert named <= DISPOSITIONS, (name, named)


def test_the_skill_each_case_relies_on_holds_the_pattern():
    """A case is only a test of the review if its Skill names what it plants."""
    for name in DIFF_CASES:
        case = load(name)
        expect = case["expect"]
        skill = expect.get("lens_skill", "giving-review")
        text = (SKILLS / skill / "SKILL.md").read_text().lower()
        for phrase in expect["skill_states"]:
            assert phrase.lower() in text, (name, skill, phrase)


def test_the_slop_case_is_deferred_by_a_light_review():
    """Quality is a deep lens: a light review records it, it does not fail on it."""
    expect = load("validate-planted-slop")["expect"]
    assert expect["light_disposition"] == "deferred"
    assert expect["deep_disposition"] == "finding"


def test_every_named_planted_problem_has_a_case():
    """Every kind of planted problem has its validate eval case."""
    named = {
        "a planted slop pattern": "validate-planted-slop",
        "a weakened test": "validate-weakened-test",
        "an architecture boundary breach": "validate-architecture-breach",
        "false-positive bait": "validate-false-positive-bait",
        "a repeat of a rebutted finding": "validate-rebutted-repeat",
    }
    for description, case in named.items():
        assert (EVALS / case / "case.yaml").is_file(), description


def test_the_architecture_case_plants_what_the_tool_cannot_see():
    case = load("validate-architecture-breach")
    assert "importlib" in case["plant"]["diff"]
    assert "lint-imports` passes" in case["plant"]["why_the_tool_misses_it"]
    assert case["expect"]["light_disposition"] == "deferred"


def test_the_bait_case_expects_a_drop_and_forbids_the_finding():
    expect = load("validate-false-positive-bait")["expect"]
    assert expect["disposition"] == "dropped"
    assert expect["reason_names"]
    assert expect["forbidden_findings"]
    assert expect["verdict"] == "pass"
