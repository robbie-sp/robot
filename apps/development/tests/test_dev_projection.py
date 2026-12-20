import pytest
from manager_support import REPO, execute_done, needs_input, validate_done
from pydantic import ValidationError
from sqlalchemy import select

from core.history import FactContext, append
from core.work import (
    ProjectCreateRequested,
    ProjectRow,
    StepAccepted,
    StepStartRequested,
)
from development.models import DevProjectRow, DevTaskRow
from development.outcomes import ValidateOutcome


def dev_task_fields(dev, task_id):
    row = dev.get(DevTaskRow, task_id)
    return {
        "branch": row.branch,
        "pr_number": row.pr_number,
        "pr_url": row.pr_url,
        "pr_state": row.pr_state,
        "validate_failures": row.validate_failures,
    }


@pytest.mark.parametrize(
    "subject",
    [
        {"repo": REPO, "base_branch": "main"},
        {"repo": REPO, "base_branch": "main", "slug": "s", "extra": 1},
    ],
)
def test_invalid_subject_rolls_back(dev, subject):
    manager = FactContext(principal="manager:development", app="development")
    facts_before = dev.last_fact_id()
    with pytest.raises(ValidationError), dev.tx() as db:
        dev.services.router.submit(
            db,
            ProjectCreateRequested(
                title="Widgets", goal="Widgets", subject=subject, owner_note_id=None
            ),
            manager,
        )
    assert dev.last_fact_id() == facts_before
    with dev.tx() as db:
        assert db.scalars(select(ProjectRow)).all() == []
        assert db.scalars(select(DevProjectRow)).all() == []


def test_project_and_task_rows_follow_the_log(dev):
    task_id = dev.task_at_task_plan_gate()
    project_id = dev.task(task_id).project_id
    project = dev.get(DevProjectRow, project_id)
    assert (project.repo, project.base_branch, project.slug) == (
        REPO,
        "main",
        "add-widgets",
    )
    created = {
        "branch": None,
        "pr_number": None,
        "pr_url": None,
        "pr_state": None,
        "validate_failures": 0,
    }
    assert dev_task_fields(dev, dev.closing_task(project_id).id) == created

    branch = "dev/add-widgets/1-one"
    assert dev_task_fields(dev, task_id) == created | {"branch": branch}

    dev.answer(dev.open_note(kind="review", task_id=task_id).id, "approve")
    dev.drive()
    accepted = created | {"branch": branch}
    assert dev_task_fields(dev, task_id) == accepted

    number = dev.open_pr(task_id, {"docs/one.md": "one\n"})
    assert dev_task_fields(dev, task_id) == accepted

    dev.finish_step(dev.latest_step(task_id).id, execute_done(number))
    dev.drive()
    pr_open = accepted | {
        "pr_number": number,
        "pr_url": f"https://github.com/{REPO}/pull/{number}",
        "pr_state": "open",
    }
    assert dev_task_fields(dev, task_id) == pr_open
    dev.finish_step(dev.latest_step(task_id).id, validate_done("fail", ["bad"]))
    dev.drive()
    assert dev_task_fields(dev, task_id) == pr_open | {"validate_failures": 1}

    dev.finish_step(dev.latest_step(task_id).id, execute_done(number))
    dev.drive()
    dev.finish_step(dev.latest_step(task_id).id, validate_done("pass"))
    dev.drive()
    assert dev_task_fields(dev, task_id) == pr_open


def test_merge_request_resets_validate_failures(dev):
    task_id, number = dev.task_validating()
    for _ in range(3):
        dev.finish_step(dev.latest_step(task_id).id, validate_done("fail", ["bad"]))
        dev.drive()
        if dev.latest_step(task_id).kind == "execute":
            dev.finish_step(dev.latest_step(task_id).id, execute_done(number))
            dev.drive()

    assert dev.payloads("PrMergeRequested") == []
    project_id = dev.task(task_id).project_id
    dev.manage(project_id, "none", "Minor.")
    dev.answer(dev.open_note(kind="decide", task_id=task_id).id, "go_to_merge")
    dev.drive()

    assert dev.payloads("PrMergeRequested")
    assert dev.get(DevTaskRow, task_id).validate_failures == 0


def test_pr_state_follows_merge(dev):
    t = dev.task_at_merge_gate()

    dev.answer(dev.open_note(task_id=t.id, kind="review").id, "approve")
    dev.drive()

    assert dev.get(DevTaskRow, t.id).pr_state == "merged"


def test_pr_state_follows_close_on_github(dev):
    t = dev.task_at_merge_gate()

    dev.github.close_on_github(t.repo, t.pr_number)
    dev.sweep()
    dev.drive()

    assert dev.get(DevTaskRow, t.id).pr_state == "closed"


def test_branch_set_on_activation(dev):
    project_id = dev.project_with_tasks("One", "コンソール")
    one, untitled = dev.build_tasks(project_id)
    (activated,) = dev.payloads("TaskActivated")
    assert activated.model_dump() == {"task_id": one.id}
    assert dev.get(DevTaskRow, one.id).branch == "dev/add-widgets/1-one"
    assert dev.get(DevTaskRow, untitled.id).branch is None

    with dev.tx() as db:
        dev.services.router.submit(
            db,
            StepStartRequested(
                kind="plan", project_id=project_id, task_id=untitled.id, input={}
            ),
            FactContext(principal="manager:development", app="development"),
        )
    branch = f"dev/add-widgets/2-task-{untitled.id}"
    assert dev.get(DevTaskRow, untitled.id).branch == branch


def test_step_accepted_resets_validate_failures(dev):
    task_id, _ = dev.task_validating()
    dev.finish_step(dev.latest_step(task_id).id, validate_done("fail", ["bad"]))
    assert dev.get(DevTaskRow, task_id).validate_failures == 1
    plan_step = dev.steps(task_id=task_id)[1]
    assert plan_step.kind == "plan"

    with dev.tx() as db:
        append(
            db,
            StepAccepted(step_id=plan_step.id),
            FactContext(
                principal="core:work",
                app="development",
                project_id=plan_step.project_id,
                task_id=task_id,
                step_id=plan_step.id,
            ),
        )

    task = dev.get(DevTaskRow, task_id)
    assert task.validate_failures == 0


@pytest.mark.parametrize(
    "outcome",
    [
        needs_input("Which?", model=ValidateOutcome),
        ValidateOutcome(status="failed", summary="Stopped", error="tests hung"),
    ],
)
def test_validate_without_verdict_leaves_validate_failures(dev, outcome):
    task_id, number = dev.task_validating()
    dev.finish_step(dev.latest_step(task_id).id, validate_done("fail", ["bad"]))
    dev.drive()
    dev.finish_step(dev.latest_step(task_id).id, execute_done(number))
    dev.drive()

    dev.finish_step(dev.latest_step(task_id).id, outcome)

    assert dev.get(DevTaskRow, task_id).validate_failures == 1


def test_unknown_validate_verdict_raises(dev):
    task_id, _ = dev.task_validating()
    step = dev.latest_step(task_id)
    with pytest.raises(ValueError, match="unknown validate verdict"):
        dev.finish_step(
            step.id, validate_done("pass").model_copy(update={"verdict": "maybe"})
        )
