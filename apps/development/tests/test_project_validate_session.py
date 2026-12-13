"""A Project validate Step's Session: its context, outcome and prompt."""

from pathlib import Path

import pytest
from manager_support import (
    finding,
    validate_done,
)

from core.work import StepRow
from core.work.sessions.app import OutcomeInvalid
from development.context import _contract
from development.models import DevTaskRow
from development.outcomes import FullCheck, ValidateOutcome, outcome_model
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
