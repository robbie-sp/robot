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
CASES = (
    "validate-planted-slop",
    "validate-weakened-test",
    "validate-architecture-breach",
    "validate-false-positive-bait",
)
DISPOSITIONS = {"finding", "deferred", "flag", "dropped"}


def load(name):
    return yaml.safe_load((EVALS / name / "case.yaml").read_text())


def test_every_case_is_well_formed():
    for name in CASES:
        case = load(name)
        assert case["name"] == name
        assert {"name", "covers", "origin", "notes", "plant", "expect"} <= set(case)
        assert case["plant"]["what"]
        assert case["plant"]["diff"].strip()


def test_every_case_names_a_disposition_the_outcome_has():
    for name in CASES:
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
    for name in CASES:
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


def test_design_condition_13_has_a_case_each():
    """Every validate eval case design §3 condition 13 names exists."""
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
