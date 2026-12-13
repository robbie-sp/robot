"""A Project validate Step's Session: its context, outcome and prompt."""

from pathlib import Path

import pytest
from manager_support import (
    FULL_CHECK,
    finding,
    report,
    validate_done,
)

from core.work import StepRow
from core.work.sessions.app import OutcomeInvalid
from development.context import _contract
from development.models import DevTaskRow
from development.outcomes import Dropped, FullCheck, ValidateOutcome, outcome_model
from development.steps import StepInput, step_extensions

OUTCOME = Path("/tmp/outcome.json")  # noqa: S108


def merged_project(dev, tmp_path):
    """A Project whose one Task merged, and whose closing Task is still ready."""
    task_id, _number = dev.task_validating(files={"src/one.py": "ONE = 1\n"})
    dev.finish_step(dev.latest_step(task_id).id, validate_done("pass"))
    dev.drive()
    dev.answer(dev.open_note(kind="review", task_id=task_id).id, "approve")
    dev.drive()
    return dev.task(task_id).project_id


def start_project_validate(dev, project_id):
    with dev.tx() as db:
        dev.manager.start_step(db, "validate", project_id, None, StepInput())
    dev.drive()
    step = dev.latest_project_step(project_id)
    assert step.kind == "validate"
    return step


def test_the_context_lists_merged_files_and_no_task(dev, tmp_path):
    project_id = merged_project(dev, tmp_path)
    step = start_project_validate(dev, project_id)

    with dev.tx() as db:
        spec = dev.services.apps["development"].runtime.sessions.spec(
            db, step, tmp_path, OUTCOME
        )
    prompt = spec.prompt
    assert "## Merged changes" in prompt
    assert "src/one.py" in prompt
    assert "## This Task" not in prompt
    assert "- mode: deep" in prompt
    assert "all seven" in prompt
    assert '"verdict": "pass" | "fail"' in prompt
    assert "ROBOT_DOCUMENT_DIR" not in prompt.split("## Outcome contract")[0]
    assert spec.env == {}
    assert [p.name for p in spec.system_prompt_files] == [
        "common.md",
        "project-validate.md",
    ]
    assert all(p.is_file() for p in spec.system_prompt_files)
    assert any(p.name == "pi-subagents" for p in spec.extensions)
    assert any(p.name == "pi-subagents" for p in step_extensions("validate"))


def test_a_task_validate_step_still_reads_no_merged_files(dev, tmp_path):
    task_id, _ = dev.task_validating()
    step = dev.latest_step(task_id)
    with dev.tx() as db:
        sessions = dev.services.apps["development"].runtime.sessions
        assert sessions.project_changes(db, step) == ([], [])
        assert "- mode: light" in sessions.spec(db, step, tmp_path, OUTCOME).prompt


def test_the_project_validate_contract_is_the_validate_shape():
    contract = _contract(StepRow(task_id=None, kind="validate"))
    assert '"verdict"' in contract
    assert '"plan_change"' not in contract


def test_a_project_validate_outcome_is_a_validate_outcome(dev):
    step = StepRow(task_id=None, kind="validate")
    assert outcome_model(step, None) is ValidateOutcome
    with dev.tx() as db:
        sessions = dev.services.apps["development"].runtime.sessions
        bad = validate_done("pass").model_copy(
            update={
                "check": FullCheck(command="platform/check", exit_code=1, summary="x")
            }
        )
        with pytest.raises(OutcomeInvalid, match="exit 0"):
            sessions.parse_outcome(db, step, bad.model_dump(mode="json"))


def test_a_done_project_validate_step_leaves_validate_failures_alone(dev, tmp_path):
    project_id = merged_project(dev, tmp_path)
    before = {
        t.id: dev.get(DevTaskRow, t.id).validate_failures for t in dev.tasks(project_id)
    }
    step = start_project_validate(dev, project_id)
    dev.finish_step(step.id, validate_done("fail", [finding("Gap")]))
    after = {
        t.id: dev.get(DevTaskRow, t.id).validate_failures for t in dev.tasks(project_id)
    }
    assert before == after


def project_prompt(dev, project_id, tmp_path):
    """The prompt of the Project's latest Step, ledger and all."""
    sessions = dev.services.apps["development"].runtime.sessions
    with dev.tx() as db:
        step = db.get_one(StepRow, dev.latest_project_step(project_id).id)
        return sessions.spec(db, step, tmp_path, OUTCOME).prompt


def finish_round(dev, project_id, problem, finding_id, *, dropped=()):
    """Finish the Project's latest validate Step as a failed round."""
    dev.finish_step(
        dev.latest_project_step(project_id).id,
        ValidateOutcome(
            check=FULL_CHECK,
            status="done",
            summary=f"Round: {problem}",
            verdict="fail",
            findings=[finding(problem, finding_id=finding_id)],
            deferred=[finding(f"{problem} (deferred)", finding_id=f"{finding_id}d")],
            dropped=list(dropped),
            report=report(),
        ),
    )
    dev.drive()


def test_a_second_round_renders_the_first_rounds_ledger(dev, tmp_path):
    project_id = merged_project(dev, tmp_path)
    start_project_validate(dev, project_id)
    claim = Dropped(
        lens="correctness",
        path="a.py",
        claim="off by one",
        reason="the loop is exclusive",
    )
    finish_round(dev, project_id, "No test", "p:r1:1", dropped=[claim])
    start_project_validate(dev, project_id)

    prompt = project_prompt(dev, project_id, tmp_path)
    assert "## Review ledger" in prompt
    assert "[p:r1:1]" in prompt
    assert "- deferred: [p:r1:1d] tests · a.py:3 — No test (deferred)" in prompt
    assert (
        "- dropped: correctness · a.py claimed 'off by one' — "
        "refuted: the loop is exclusive"
    ) in prompt
    assert "answered" not in prompt


def test_a_first_round_renders_no_ledger(dev, tmp_path):
    project_id = merged_project(dev, tmp_path)
    start_project_validate(dev, project_id)

    assert "## Review ledger" not in project_prompt(dev, project_id, tmp_path)


def test_the_ledger_holds_only_this_projects_validate_rounds(dev, tmp_path):
    other_id = merged_project(dev, tmp_path)
    start_project_validate(dev, other_id)
    finish_round(dev, other_id, "Other project's problem", "o:r1:1")

    project_id = merged_project(dev, tmp_path)
    assert project_id != other_id
    start_project_validate(dev, project_id)
    finish_round(dev, project_id, "Own problem", "p:r1:1")
    start_project_validate(dev, project_id)

    prompt = project_prompt(dev, project_id, tmp_path)
    assert "Own problem" in prompt
    assert "Other project's problem" not in prompt
    kinds = {step.kind for step in dev.project_steps(project_id)}
    assert kinds - {"validate"}  # a non-validate Step precedes, and is not listed


def test_rounds_render_in_step_order(dev, tmp_path):
    project_id = merged_project(dev, tmp_path)
    start_project_validate(dev, project_id)
    finish_round(dev, project_id, "First problem", "p:r1:1")
    start_project_validate(dev, project_id)
    finish_round(dev, project_id, "Second problem", "p:r2:1")
    start_project_validate(dev, project_id)

    prompt = project_prompt(dev, project_id, tmp_path)
    assert prompt.index("[p:r1:1]") < prompt.index("[p:r2:1]")
