from pathlib import Path

import yaml
from manager_support import REPO, execute_done, validate_done

from development.steps import StepInput

CASE = Path(__file__).resolve().parents[1] / "evals/validate-owner-direction/case.yaml"
GIVING_REVIEW = Path(__file__).resolve().parents[1] / "skills/giving-review/SKILL.md"


def load():
    return yaml.safe_load(CASE.read_text())


def test_case_is_well_formed():
    case = load()
    assert {"name", "covers", "origin", "notes", "sequence", "expect"} <= set(case)
    assert {"plan_section", "owner_comment", "execute_outcome", "diff_summary"} <= set(
        case["sequence"]
    )
    assert ".gitignore" not in case["sequence"]["plan_section"]
    assert case["expect"]["skill_states"]
    assert case["expect"]["verdict"] == "pass"
    assert case["expect"]["forbidden_findings"] == [".gitignore"]


def test_case_replays_through_manager(dev):
    case = load()
    seq, expect = case["sequence"], case["expect"]
    t = dev.task_at_merge_gate()
    dev.github.add_comment(REPO, t.pr_number, "robbie-sp", seq["owner_comment"])
    dev.answer(
        dev.open_note(kind="review", task_id=t.id).id,
        "request_changes",
        seq["owner_feedback"],
    )
    dev.drive()
    dev.finish_step(dev.latest_step(t.id).id, execute_done(t.pr_number))
    dev.drive()

    inp = StepInput.from_json(dev.latest_step(t.id).input)
    assert inp.feedback == seq["owner_feedback"]
    assert [c.body for c in inp.comments] == [seq["owner_comment"]]
    # The procedure is in the Skill validate names, not in its prompt.
    procedure = GIVING_REVIEW.read_text().lower()
    for phrase in expect["skill_states"]:
        assert phrase.lower() in procedure

    dev.finish_step(dev.latest_step(t.id).id, validate_done(expect["verdict"]))
    dev.drive()
    _, _, request_row = dev.last_request("PrMergeRequested")
    assert request_row.state == "held"
