from uuid import uuid4

from trust_support import arrive, hold_task_create, set_threshold

from core.history import append
from core.policy import TrustLevel, trust_level
from core.work import SessionStarted, TaskAbandonRequested


def running_execute_step(dev):
    """A Task with an execute Step whose Session is running; returns the ids."""
    task_id = dev.task_executing()
    step = dev.latest_step(task_id)
    dev.activate_step(step.id)
    with dev.tx() as db:
        append(
            db,
            SessionStarted(step_id=step.id, run_id=uuid4().hex),
            dev._worker(db, step.id),
        )
    task = dev.task(task_id)
    return {"project_id": task.project_id, "task_id": task_id, "step_id": step.id}


def hold(dev, state, *, level: TrustLevel = "unknown"):
    with dev.tx() as db:
        set_threshold(db, "trusted")
        item_id = arrive(db, project_id=state["project_id"])
        return hold_task_create(
            db, dev.services.router, state, item_id=item_id, level=level
        )


def test_trust_hold_raises_the_note_and_leaves_step_and_task_alone(dev):
    state = running_execute_step(dev)

    request_id = hold(dev, state)
    dev.drive()

    note = dev.open_note(kind="authorise", task_id=state["task_id"])
    assert note.request_id == request_id
    assert [r["id"] for r in note.responses] == [
        "approve_once",
        "approve_and_trust",
        "decline",
    ]
    assert dev.step(state["step_id"]).state == "active"
    assert dev.task(state["task_id"]).state != "blocked"
    assert len(dev.notes(kind="authorise")) == 1


def test_approving_and_trusting_runs_the_request_and_leaves_the_step(dev):
    state = running_execute_step(dev)
    request_id = hold(dev, state)
    dev.drive()

    dev.answer(dev.open_note(kind="authorise").id, "approve_and_trust")
    dev.drive()

    assert dev.request(request_id).state == "done"
    assert dev.step(state["step_id"]).state == "active"
    with dev.tx() as db:
        assert trust_level(db, "github", "friend", verified=True) == "trusted"


def test_declining_leaves_the_step_and_raises_nothing_more(dev):
    state = running_execute_step(dev)
    request_id = hold(dev, state)
    dev.drive()
    before = len(dev.notes())

    dev.answer(dev.open_note(kind="authorise").id, "decline")
    dev.drive()

    assert dev.request(request_id).state == "declined"
    assert dev.step(state["step_id"]).state == "active"
    assert len(dev.notes()) == before


def test_a_closed_task_skips_the_note(dev):
    state = running_execute_step(dev)
    dev.owner(TaskAbandonRequested(task_id=state["task_id"], reason="no"))
    dev.drive()

    hold(dev, state)
    dev.drive()

    assert not dev.notes(kind="authorise")
