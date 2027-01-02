from pathlib import Path

import pytest
from manager_support import (
    asking,
    execute_done,
    spike_outcome,
    spikes_of,
    task_plan_done,
    validate_done,
)
from sqlalchemy import select

from core.history import FactRow
from core.work import (
    Advance,
    Rerun,
    Settled,
    StepAccepted,
    StepAcceptRequested,
    StepRow,
)
from development.manager import manager, projects, tasks
from development.steps import StepInput

# The Fact types of a Task's flow, recorded on the Manager that sequenced Steps
# itself, before Core's sequencer took that over.
EXPECTED = [
    "StepDone",
    "StepAcceptRequested",
    "RequestHeld",
    "NoteRaiseRequested",
    "RequestAllowed",
    "NoteRaised",
    "RequestDone",
    "TaskBlockRequested",
    "RequestAllowed",
    "TaskBlocked",
    "RequestDone",
    "NoteAnswerRequested",
    "RequestAllowed",
    "NoteAnswered",
    "RequestApproved",
    "StepAccepted",
    "RequestDone",
    "RequestDone",
    "TaskUnblockRequested",
    "RequestAllowed",
    "TaskUnblocked",
    "RequestDone",
    "StepStartRequested",
    "RequestAllowed",
    "StepCreated",
    "RequestDone",
    "StepDone",
    "StepStartRequested",
    "RequestAllowed",
    "StepCreated",
    "RequestDone",
    "StepDone",
    "StepStartRequested",
    "RequestAllowed",
    "StepCreated",
    "RequestDone",
    "StepDone",
    "StepStartRequested",
    "RequestAllowed",
    "StepCreated",
    "RequestDone",
    "StepDone",
    "PrMergeRequested",
    "RequestHeld",
    "NoteRaiseRequested",
    "RequestAllowed",
    "NoteRaised",
    "RequestDone",
    "TaskBlockRequested",
    "RequestAllowed",
    "TaskBlocked",
    "RequestDone",
]


def test_task_flow_fact_sequence(dev):
    """Plan, gate, approve, execute, failed validate, execute, passed validate.

    The design Step and its gate come first, before the Facts it measures.
    """
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    dev.finish_step(dev.latest_step(task.id).id, task_plan_done())
    dev.drive()
    dev.answer(dev.open_note(kind="review", task_id=task.id).id, "approve")
    dev.drive()
    dev.write_document(dev.latest_step(task.id).id)
    start = dev.last_fact_id()
    dev.finish_step(dev.latest_step(task.id).id, task_plan_done())
    dev.drive()
    assert dev.payloads(StepAcceptRequested.__name__)
    dev.answer(dev.open_note(kind="review", task_id=task.id).id, "approve")
    dev.drive()
    assert dev.payloads(StepAccepted.__name__)
    number = dev.open_pr(task.id, {"docs/one.md": "one\n"})
    dev.finish_step(dev.latest_step(task.id).id, execute_done(number))
    dev.drive()
    dev.finish_step(dev.latest_step(task.id).id, validate_done("fail", ["bad"]))
    dev.drive()
    dev.finish_step(dev.latest_step(task.id).id, execute_done(number))
    dev.drive()
    dev.finish_step(dev.latest_step(task.id).id, validate_done("pass"))
    dev.drive()

    with dev.tx() as db:
        types = list(
            db.scalars(
                select(FactRow.type).where(FactRow.id > start).order_by(FactRow.id)
            )
        )
    assert [s.kind for s in dev.steps(task_id=task.id)] == [
        "design",
        "plan",
        "execute",
        "validate",
        "execute",
        "validate",
    ]
    assert dev.payloads("PrMergeRequested")
    assert types == EXPECTED


def test_manager_does_not_sequence():
    """Development's one reaction on StepAccepted acts on Project Steps only."""
    assert manager.REACTIONS[StepAccepted] is projects.step_accepted
    assert not hasattr(tasks, "step_accepted")
    assert not hasattr(tasks, "task_step_done")
    source = Path(manager.__file__).read_text()
    assert "steps[0]" not in source


def _judge(dev, step):
    with dev.tx() as db:
        return dev.manager.judge(db, db.get_one(StepRow, step.id), step.result)


def _done_step(dev, kind):
    """A done Task Step of `kind`, reached with no Core reaction after its finish."""
    if kind == "spike":
        task, _ = asking(dev, "Does A hold?")
        (spike,) = spikes_of(dev, task)
        dev.finish_step(spike.id, spike_outcome("A holds"))
        return dev.steps(task_id=task.id)[-1]
    task_id, _ = dev.task_validating()
    if kind == "validate":
        dev.finish_step(dev.latest_step(task_id).id, validate_done("pass"))
    return [s for s in dev.steps(task_id=task_id) if s.kind == kind][-1]


def _declared_kinds(dev):
    return dev.services.apps["development"].manifest.task_types["build"].steps


@pytest.mark.parametrize("kind", ["design", "plan", "execute", "validate", "spike"])
def test_every_declared_task_step_kind_is_judged(dev, kind):
    assert kind in _declared_kinds(dev)
    step = _done_step(dev, kind)
    assert step.kind == kind

    assert isinstance(_judge(dev, step), Advance | Rerun | Settled)


def test_the_manifest_declares_only_kinds_the_manager_judges(dev):
    assert set(_declared_kinds(dev)) == {
        "design",
        "plan",
        "execute",
        "validate",
        "spike",
    }


def test_judge_refuses_a_kind_the_manifest_does_not_declare(dev):
    task_id, _ = dev.task_validating()
    step = dev.latest_step(task_id)
    assert "bogus" not in _declared_kinds(dev)
    with dev.tx() as db:
        row = db.get_one(StepRow, step.id)
        row.kind = "bogus"
        with pytest.raises(ValueError, match="unknown Step kind"):
            dev.manager.judge(db, row, {})
        db.rollback()


def test_judge_returns_settled_when_the_rounds_are_spent(dev):
    task_id, number = dev.task_validating()
    for round_ in (1,):
        dev.finish_step(
            dev.latest_step(task_id).id, validate_done("fail", [f"F{round_}"])
        )
        dev.drive()
        dev.finish_step(dev.latest_step(task_id).id, execute_done(number))
        dev.drive()
    last = dev.latest_step(task_id)
    dev.finish_step(last.id, validate_done("fail", ["Still F"]))
    project_id = dev.task(task_id).project_id
    assert dev.manage_steps(project_id) == []

    with dev.tx() as db:
        step = db.get_one(StepRow, last.id)
        assert dev.manager.judge(db, step, step.result) == Settled()
    dev.drive()

    (manage,) = dev.manage_steps(project_id)
    assert StepInput.from_json(manage.input).situation == "rounds"
    assert manage.task_id is None
    task = dev.task(task_id)
    assert (task.state, task.blocked_reason) == ("blocked", "awaiting the Manager")
    assert dev.latest_step(task_id).id == last.id
