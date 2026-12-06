"""The rebutted-repeat eval case: its deterministic part.

Round 2 of a validate must receive round 1's finding, the rebuttal execute
answered it with, and the candidate round 1 dropped, so it can tell a repeat
from a new finding.
"""

from pathlib import Path

import yaml
from manager_support import FULL_CHECK, REPO, report

from core.work import StepRow
from development.context import render_context
from development.outcomes import (
    Answer,
    Dropped,
    ExecuteOutcome,
    Finding,
    ValidateOutcome,
)
from development.steps import StepInput

CASE = Path(__file__).resolve().parents[1] / "evals/validate-rebutted-repeat/case.yaml"
WORKDIR = Path("/tmp/worktree")  # noqa: S108
OUTCOME_PATH = Path("/tmp/outcome.json")  # noqa: S108


def load():
    return yaml.safe_load(CASE.read_text())


def test_case_is_well_formed():
    case = load()
    assert {"name", "covers", "origin", "notes", "sequence", "expect"} <= set(case)
    seq = case["sequence"]
    assert {"round_1_finding", "round_1_dropped", "execute_answer"} <= set(seq)
    # The rebuttal rejects the finding, which is what round 2 must not re-raise.
    assert seq["execute_answer"]["disposition"] == "rejected"
    assert seq["execute_answer"]["to"] == seq["round_1_finding"]["id"]
    assert case["expect"]["verdict"] == "pass"
    assert case["expect"]["forbidden_findings"]


def test_round_two_context_carries_the_rebuttal(dev):
    case = load()
    seq, expect = case["sequence"], case["expect"]
    task_id, number = dev.task_validating()
    raised = Finding.model_validate(seq["round_1_finding"])
    dev.finish_step(
        dev.latest_step(task_id).id,
        ValidateOutcome(
            check=FULL_CHECK,
            status="done",
            summary="Round 1",
            verdict="fail",
            findings=[raised],
            dropped=[Dropped.model_validate(seq["round_1_dropped"])],
            report=report(),
        ),
    )
    dev.drive()
    dev.finish_step(
        dev.latest_step(task_id).id,
        ExecuteOutcome(
            status="done",
            summary="Answered round 1",
            pr_number=number,
            pr_url=f"https://github.com/{REPO}/pull/{number}",
            answers=[Answer.model_validate(seq["execute_answer"])],
        ),
    )
    dev.drive()

    sessions = dev.services.apps["development"].runtime.sessions
    with dev.tx() as db:
        step = db.get_one(StepRow, dev.latest_step(task_id).id)
        assert step.kind == "validate"
        prompt = sessions.spec(db, step, WORKDIR, OUTCOME_PATH).prompt
    for expected in expect["ledger_contains"]:
        assert expected in prompt, expected


def test_the_renderer_is_the_one_the_case_relies_on():
    """The case is about context assembly, so it names the function it tests."""
    assert render_context.__module__ == "development.context"
    assert StepInput.model_fields["findings"].annotation == list[Finding]
