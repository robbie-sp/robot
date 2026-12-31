"""Texts that become a Note's title or label and name a Task by number alone."""

import json

import pytest
from manager_support import create_ops, manage_done, plan_done
from session_support import subscriber_runner
from work_support import append_fact

from core.work import SessionStarted, StepRow
from core.work.sessions.harness import HarnessResult
from core.work.sessions.runner import SessionRunner
from development.outcomes import DevPlanChange, Flag
from development.steps import StepInput

FLAG = Flag(what="Task 2 is blocked.", why="It matters.", suggestion="Unblock it.")


def run_session(dev, step, outcome):
    """Start and end the Step's Session with `outcome`, as the Session runner does."""
    path = dev.tmp_path / "outcome.json"
    path.write_text(json.dumps(outcome.model_dump(mode="json")))
    settled = HarnessResult(
        settled=True,
        aborted=False,
        timed_out=False,
        exit_code=0,
        tokens=None,
        cost_usd=None,
        error=None,
        model_error=None,
    )
    sessions = dev.services.apps["development"].runtime.sessions
    runner = SessionRunner(
        dev.services, {"development": sessions}, subscriber_runner(dev.services)
    )
    with dev.tx() as db:
        started = append_fact(
            db,
            SessionStarted(step_id=step.id, run_id="run"),
            step.project_id,
            step.task_id,
            step.id,
        )
        runner.finish(db, db.get_one(StepRow, step.id), started.id, settled, path)
    dev.drive()


def plan_step(dev):
    return dev.latest_project_step(dev.new_project())


def manage_step(dev):
    project_id = dev.new_project()
    dev.raise_note("Rework it", project_id=project_id)
    dev.drive()
    return dev.latest_manage(project_id)


RENAMING = DevPlanChange.model_validate(
    {"project": {"title": "After Task 2", "goal": "g"}}
)


@pytest.mark.parametrize(
    ("make_step", "outcome", "field"),
    [
        (
            plan_step,
            plan_done(create_ops("One")).model_copy(update={"flags": [FLAG]}),
            "flags[0].what",
        ),
        (
            manage_step,
            manage_done("plan", alternatives=["Fix Task 2 first"]),
            "move.alternatives[0]",
        ),
        (
            plan_step,
            plan_done(create_ops("Finish Task 2")),
            "plan_change.ops[0].title",
        ),
        (plan_step, plan_done(RENAMING), "plan_change.project.title"),
    ],
    ids=["flag", "alternative", "Task title", "Project title"],
)
def test_a_bare_task_number_bound_for_a_note_fails_the_step_and_not_the_manager(
    dev, make_step, outcome, field
):
    step = make_step(dev)

    run_session(dev, step, outcome)

    retry = dev.latest_project_step(step.project_id)
    assert dev.step(step.id).state == "failed"
    assert (retry.kind, retry.state) == (step.kind, "pending")
    failure = StepInput.from_json(retry.input).previous_failure
    assert failure is not None
    assert field in failure


def test_a_project_named_after_a_task_number_by_the_owner_raises_its_notes(dev):
    project_id = dev.project_at_design_gate("Fix Task 3\nIt is broken.")

    note = dev.open_note(kind="review", project_id=project_id)
    assert note.title == "Project design: Fix Task 3"


def test_a_task_stored_with_a_task_number_in_its_title_raises_its_notes(dev):
    task_id = dev.task_at_task_plan_gate("Finish Task 2")

    note = dev.open_note(kind="review", task_id=task_id)
    assert note.title == "Task plan: Finish Task 2"
