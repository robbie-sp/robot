import pytest
from manager_support import DEFAULT_TEXT, needs_input, task_plan_done

from core.history import FactRow
from core.inbox import NoteAnswered
from core.work import TaskAbandonRequested
from development.manager import failures
from development.steps import QA, StepInput


def test_needs_input_steer_and_answer(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    step = dev.latest_step(task.id)

    dev.finish_step(step.id, needs_input("Which module?"))
    dev.drive()

    blocked = dev.task(task.id)
    assert (blocked.state, blocked.blocked_on) == ("blocked", "owner")
    assert dev.notes(kind="question", task_id=task.id) == []
    dev.manage(project_id, "none", "Only the owner knows which module.")
    note = dev.open_note(kind="question", task_id=task.id)
    assert "Only the owner knows" in note.body_md
    assert note.provenance["step_id"] == str(step.id)
    assert "Which module?" in note.body_md

    dev.answer(note.id, "answer", "core.work")
    dev.drive()

    assert dev.task(task.id).state == "active"
    rerun = dev.latest_step(task.id)
    assert rerun.id != step.id
    assert (rerun.kind, rerun.state) == ("design", "pending")
    assert StepInput.from_json(rerun.input) == StepInput(
        qa=[QA(question="Which module?", answer="core.work")]
    )


def test_failure_retry_then_decide(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    first = dev.latest_step(task.id)

    dev.fail_step(first.id)
    dev.drive()

    second = dev.latest_step(task.id)
    assert second.id != first.id
    assert (second.kind, second.state) == ("design", "pending")
    assert StepInput.from_json(second.input) == StepInput(
        previous_failure="pi exited early"
    )
    assert dev.task(task.id).state == "active"

    dev.fail_step(second.id, "timed out")
    dev.drive()

    assert dev.latest_step(task.id).id == second.id
    assert dev.task(task.id).state == "blocked"
    note = dev.open_note(kind="decide", task_id=task.id)
    assert [r["id"] for r in note.responses] == ["retry", "abandon_task", "guidance"]
    assert note.provenance["step_id"] == str(second.id)
    assert "timed out" in note.body_md

    dev.answer(note.id, "retry")
    dev.drive()

    third = dev.latest_step(task.id)
    assert third.id != second.id
    assert (third.kind, third.input) == ("design", first.input)
    assert dev.task(task.id).state == "active"

    dev.fail_step(third.id)
    dev.drive()

    assert dev.latest_step(task.id).id != third.id
    assert dev.latest_step(task.id).state == "pending"


def test_project_failure_decide_has_no_block(dev):
    project_id = dev.new_project()
    dev.fail_step(dev.latest_project_step(project_id).id)
    dev.drive()
    dev.fail_step(dev.latest_project_step(project_id).id)
    dev.drive()

    note = dev.open_note(kind="decide", project_id=project_id)
    assert note.task_id is None
    assert [r["id"] for r in note.responses] == ["retry", "abandon_project", "guidance"]
    assert dev.payloads("TaskBlockRequested") == []

    dev.answer(note.id, "abandon_project")
    dev.drive()

    assert dev.project(project_id).state == "abandoned"


def test_a_step_unrelated_to_the_failed_ones_is_retried_before_a_decide_note(dev):
    project_id = dev.new_project()
    for _ in range(2):
        dev.fail_step(dev.latest_project_step(project_id).id)
        dev.drive()
    assert len(dev.notes(kind="decide", project_id=project_id)) == 1

    with dev.tx() as db:
        dev.manager.start_step(
            db, "plan", project_id, None, StepInput(guidance="Something else")
        )
    dev.drive()
    other = dev.latest_project_step(project_id)
    dev.fail_step(other.id)
    dev.drive()

    rerun = dev.latest_project_step(project_id)
    assert (rerun.id != other.id, rerun.state) == (True, "pending")
    assert len(dev.notes(kind="decide", project_id=project_id)) == 1


def test_an_interrupted_retry_that_fails_again_raises_the_decide_note(dev):
    project_id = dev.new_project()
    dev.fail_step(dev.latest_project_step(project_id).id)
    dev.drive()
    retry = dev.latest_project_step(project_id)
    dev.activate_step(retry.id)
    dev.interrupt_step(retry.id)
    dev.drive()

    dev.fail_step(dev.latest_project_step(project_id).id, "timed out")
    dev.drive()

    (note,) = dev.notes(kind="decide", project_id=project_id)
    assert "timed out" in note.body_md


def test_decide_guidance_reruns(dev):
    project_id = dev.new_project()
    for _ in range(2):
        dev.fail_step(dev.latest_project_step(project_id).id)
        dev.drive()

    dev.answer(dev.open_note(kind="decide").id, "guidance", "Keep it small")
    dev.drive()

    step = dev.latest_project_step(project_id)
    assert (step.kind, step.state) == ("plan", "pending")
    assert StepInput.from_json(step.input) == StepInput(
        owner_text=DEFAULT_TEXT, breakdown=True, guidance="Keep it small"
    )


def test_decide_abandon_task(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    for _ in range(2):
        dev.fail_step(dev.latest_step(task.id).id)
        dev.drive()

    dev.answer(dev.open_note(kind="decide", task_id=task.id).id, "abandon_task")
    dev.drive()

    assert dev.task(task.id).state == "abandoned"
    assert dev.notes(kind="info") == []


def test_interrupted_restarts(dev):
    task_id = dev.task_executing()
    step = dev.latest_step(task_id)
    dev.activate_step(step.id)

    dev.interrupt_step(step.id)
    dev.drive()

    rerun = dev.latest_step(task_id)
    assert rerun.id != step.id
    assert (rerun.kind, rerun.state, rerun.input) == ("execute", "pending", step.input)
    assert dev.task(task_id).consecutive_failures == 0
    assert dev.notes(kind="decide") == []


def test_step_result_of_abandoned_task_ignored(dev):
    project_id = dev.project_with_tasks("One", "Two")
    one = dev.build_tasks(project_id)[0]
    step = dev.latest_step(one.id)
    dev.activate_step(step.id)
    dev.owner(TaskAbandonRequested(task_id=one.id, reason="Not now"))
    dev.drive()
    dev.write_document(step.id)
    before = dev.last_fact_id()

    dev.finish_step(step.id, task_plan_done())
    dev.drive()

    assert dev.task(one.id).state == "abandoned"
    accepts = dev.payloads("StepAcceptRequested")
    assert [a.step_id for a in accepts if a.step_id == step.id] == []
    assert dev.payloads("TaskBlockRequested") == []
    assert dev.last_fact_id() == before + 1


def test_note_answer_without_reaction_does_nothing_and_unknown_raises(dev):
    project_id = dev.project_with_tasks("One")
    dev.raise_note("Anything else?", project_id=project_id)
    dev.drive()
    dev.manage(project_id, "none", "Nothing is asked.")
    info = dev.open_note(kind="info", project_id=project_id)

    dev.answer(info.id, "acknowledge")
    before = dev.last_fact_id()
    dev.drive()
    assert dev.last_fact_id() == before

    with dev.tx() as db:
        row = db.get_one(FactRow, before)
        unknown = NoteAnswered(note_id=info.id, response="snooze", text=None)
        with pytest.raises(ValueError, match="unknown response 'snooze'"):
            failures.note_answered(dev.manager, db, row, unknown)
