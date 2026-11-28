from manager_support import create_ops, needs_input, plan_done, task_plan_done

from core.history import FactContext, FactRow, append
from core.inbox import NoteRaised
from core.work import TaskAbandonRequested
from core.work.sessions.runner import SessionRunner
from development.manager import schedule
from development.outcomes import ProjectPlanOutcome


def next_task_id(db, project_id):
    task = schedule.next_task(db, project_id)
    return None if task is None else task.id


def test_one_session_per_project(dev):
    project_id = dev.project_with_tasks("One", "Two")
    one, two = dev.build_tasks(project_id)

    dev.finish_step(dev.latest_step(one.id).id, task_plan_done())
    dev.drive()
    dev.answer(dev.open_note(kind="review", task_id=one.id).id, "approve")
    dev.drive()

    assert dev.steps(task_id=two.id) == []
    assert dev.task(two.id).state == "ready"
    with dev.tx() as db:
        assert schedule.project_busy(db, project_id)
        assert next_task_id(db, project_id) == two.id

    other_id = dev.project_with_tasks("Elsewhere")
    with dev.tx() as db:
        startable = SessionRunner(dev.services, {}).startable(db)
    assert {s.project_id for s in startable} == {project_id, other_id}


def test_plan_step_runs_while_task_held(dev):
    t = dev.task_at_merge_gate()
    assert dev.task(t.id).state == "blocked"

    dev.raise_note("What next?", project_id=t.project_id)
    dev.drive()

    plan = dev.latest_project_step(t.project_id)
    assert plan.state == "pending"
    with dev.tx() as db:
        startable = SessionRunner(dev.services, {}).startable(db)
    assert [s.id for s in startable] == [plan.id]


def test_next_task_waits_for_held_project_plan(dev):
    project_id = dev.new_project()
    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("One"))
    )
    dev.drive()

    cleanup = dev.cleanup_task(project_id)
    assert cleanup.state == "ready"
    assert dev.steps(task_id=cleanup.id) == []
    with dev.tx() as db:
        assert schedule.project_busy(db, project_id)
        assert next_task_id(db, project_id) == cleanup.id


def test_next_task_lowest_ready_position(dev):
    project_id = dev.project_with_tasks("One", "Two")
    one, two = dev.build_tasks(project_id)

    assert dev.task(one.id).state == "active"
    with dev.tx() as db:
        assert next_task_id(db, project_id) == two.id


def test_next_task_waits_for_project_plan_answer(dev):
    project_id = dev.new_project()
    dev.finish_step(
        dev.latest_project_step(project_id).id,
        needs_input("Which dir?", ProjectPlanOutcome),
    )
    dev.drive()

    cleanup = dev.cleanup_task(project_id)
    assert dev.steps(task_id=cleanup.id) == []
    with dev.tx() as db:
        assert schedule.project_busy(db, project_id)

    dev.answer(dev.open_note(kind="steer").id, "answer", "here")
    dev.drive()
    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("One"))
    )
    dev.drive()
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()

    (one,) = dev.build_tasks(project_id)
    assert dev.latest_step(one.id).kind == "plan"


def test_next_task_waits_for_project_plan_decide(dev):
    project_id = dev.new_project()
    for _ in range(2):
        dev.fail_step(dev.latest_project_step(project_id).id)
        dev.drive()

    cleanup = dev.cleanup_task(project_id)
    assert dev.open_note(kind="decide", project_id=project_id).task_id is None
    assert dev.steps(task_id=cleanup.id) == []
    with dev.tx() as db:
        assert schedule.project_busy(db, project_id)


def test_restart_note_does_not_hold_scheduling(dev):
    t = dev.task_at_merge_gate({"apps/development/x.py": "x = 1\n"})
    dev.answer(dev.open_note(kind="review", task_id=t.id).id, "approve")
    dev.drive()
    assert dev.open_note(kind="decide").task_id == t.id

    dev.finish_step(dev.latest_project_step(t.project_id).id, plan_done())
    dev.drive()

    cleanup = dev.cleanup_task(t.project_id)
    assert dev.latest_step(cleanup.id).kind == "execute"


def test_pump_after_owner_asked_empty_plan_change(dev):
    t = dev.task_at_merge_gate()
    dev.answer(dev.open_note(kind="review", task_id=t.id).id, "approve")
    dev.drive()
    replan = dev.latest_project_step(t.project_id)
    dev.raise_note("Anything else?", project_id=t.project_id)
    dev.drive()
    asked = dev.latest_project_step(t.project_id)
    assert asked.id != replan.id

    dev.finish_step(replan.id, plan_done())
    dev.drive()
    dev.finish_step(asked.id, plan_done())
    dev.drive()

    assert dev.notes(kind="info")[-1].title == "No plan change: Add widgets"
    cleanup = dev.cleanup_task(t.project_id)
    assert [s.kind for s in dev.steps(task_id=cleanup.id)] == ["execute"]


def test_pump_after_fact_without_reaction(dev):
    project_id = dev.project_with_tasks("One")
    (one,) = dev.build_tasks(project_id)
    dev.owner(TaskAbandonRequested(task_id=one.id, reason="Not needed"))
    dev.drive()
    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    with dev.tx() as db:
        append(
            db,
            NoteRaised(
                note_id=dev.last_fact_id(),
                raised_by="manager:development",
                app="development",
                kind="info",
                title="FYI",
                body_md="FYI",
                responses=[],
                priority="low",
                provenance={},
                project_id=project_id,
                task_id=None,
                request_id=None,
                target_repo=None,
                target_project_id=None,
            ),
            FactContext(
                principal="core:inbox", app="development", project_id=project_id
            ),
        )
    with dev.tx() as db:
        assert db.get_one(FactRow, dev.last_fact_id()).type == "NoteRaised"

    dev.drive()

    cleanup = dev.cleanup_task(project_id)
    assert [s.kind for s in dev.steps(task_id=cleanup.id)] == ["execute"]


def test_pending_step_of_abandoned_task_does_not_hold_project(dev):
    t = dev.task_at_merge_gate()
    dev.raise_note("What next?", project_id=t.project_id)
    dev.drive()
    asked = dev.latest_project_step(t.project_id)
    dev.activate_step(asked.id)
    dev.answer(dev.open_note(kind="review", task_id=t.id).id, "request_changes", "Fix")
    dev.drive()
    assert dev.latest_step(t.id).state == "pending"

    dev.owner(TaskAbandonRequested(task_id=t.id, reason="Changed my mind"))
    dev.drive()
    dev.finish_step(asked.id, plan_done())
    dev.drive()
    dev.finish_step(dev.latest_project_step(t.project_id).id, plan_done())
    dev.drive()

    cleanup = dev.cleanup_task(t.project_id)
    assert [s.kind for s in dev.steps(task_id=cleanup.id)] == ["execute"]


def test_pending_step_of_merged_task_does_not_hold_project(dev):
    t = dev.task_at_merge_gate()
    dev.github.add_comment(t.repo, t.pr_number, "robbie-sp", "rename foo")
    dev.sweep()
    dev.drive()
    assert (dev.latest_step(t.id).kind, dev.latest_step(t.id).state) == (
        "execute",
        "pending",
    )

    dev.github.merge_on_github(t.repo, t.pr_number, "robbie-sp")
    dev.sweep()
    dev.drive()
    assert dev.task(t.id).state == "done"
    dev.finish_step(dev.latest_project_step(t.project_id).id, plan_done())
    dev.drive()

    cleanup = dev.cleanup_task(t.project_id)
    assert [s.kind for s in dev.steps(task_id=cleanup.id)] == ["execute"]
