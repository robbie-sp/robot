from pathlib import Path

from manager_support import execute_done, task_plan_done, validate_done
from sqlalchemy import select

from core.history import FactRow
from core.work import StepAccepted, StepAcceptRequested
from development.manager import manager, tasks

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
    """Development holds no reaction on StepAccepted and no kind-to-kind table."""
    assert StepAccepted not in manager.REACTIONS
    assert not hasattr(tasks, "step_accepted")
    assert not hasattr(tasks, "task_step_done")
    source = Path(manager.__file__).read_text()
    assert "steps[0]" not in source
    assert "StepAccepted" not in source
