import pytest
from sqlalchemy import select
from work_support import (
    MANAGER,
    OWNER,
    add_tasks,
    append_fact,
    create_project,
    start_step,
)

from core.db import transaction
from core.history import FactRow
from core.work import (
    ProjectAbandonRequested,
    StepDone,
    TaskAbandonRequested,
    TaskBlockRequested,
    TaskCompleteRequested,
    TaskNotBlocked,
    TaskNotOpen,
    TaskPlanAccepted,
    TaskRow,
    TaskUnblockRequested,
)


def test_block_and_unblock(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        start_step(db, router, project_id, task_id=task_id)
        router.submit(
            db,
            TaskBlockRequested(task_id=task_id, blocked_on="owner", reason="asks"),
            MANAGER,
        )
        task = db.get_one(TaskRow, task_id)
        assert (task.state, task.blocked_on, task.blocked_reason) == (
            "blocked",
            "owner",
            "asks",
        )
        router.submit(db, TaskUnblockRequested(task_id=task_id), MANAGER)
        assert (task.state, task.blocked_on, task.blocked_reason) == (
            "active",
            None,
            None,
        )


def test_unblock_requires_blocked_task(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        with pytest.raises(TaskNotBlocked):
            router.submit(db, TaskUnblockRequested(task_id=task_id), MANAGER)


def test_task_facts_carry_task_context(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        router.submit(
            db,
            TaskBlockRequested(task_id=task_id, blocked_on="world", reason="r"),
            MANAGER,
        )
        blocked = db.scalars(select(FactRow).where(FactRow.type == "TaskBlocked")).one()
        assert (blocked.project_id, blocked.task_id, blocked.principal) == (
            project_id,
            task_id,
            "core:work",
        )


def test_plan_accepted_and_completed(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        task = db.get_one(TaskRow, task_id)
        step_id = start_step(db, router, project_id, task_id=task_id, kind="validate")
        append_fact(
            db,
            StepDone(step_id=step_id, result={"status": "done", "verdict": "fail"}),
            project_id,
            task_id,
        )
        assert task.validate_failures == 1
        append_fact(
            db, TaskPlanAccepted(task_id=task_id, commit_sha="abc"), project_id, task_id
        )
        assert task.validate_failures == 0
        router.submit(db, TaskCompleteRequested(task_id=task_id), MANAGER)
        assert task.state == "done"
        completed = db.scalars(
            select(FactRow).where(FactRow.type == "TaskCompleted")
        ).one()
        assert completed.payload == {"task_id": task_id}


def test_abandon_task(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        first, second = add_tasks(db, router, project_id, "First", "Second")
        start_step(db, router, project_id, task_id=first)
        router.submit(
            db, TaskAbandonRequested(task_id=first, reason="no longer"), MANAGER
        )
        assert db.get_one(TaskRow, first).state == "abandoned"
        abandoned = db.scalars(
            select(FactRow).where(FactRow.type == "TaskAbandoned")
        ).one()
        assert abandoned.payload == {
            "task_id": first,
            "reason": "no longer",
            "by": "manager:development",
        }
        router.submit(
            db, TaskAbandonRequested(task_id=second, reason="owner says"), OWNER
        )
        assert db.get_one(TaskRow, second).state == "abandoned"
        last = db.scalars(
            select(FactRow)
            .where(FactRow.type == "TaskAbandoned")
            .order_by(FactRow.id.desc())
            .limit(1)
        ).one()
        assert last.payload["by"] == "owner"


def test_abandon_requires_open_task(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        router.submit(db, TaskCompleteRequested(task_id=task_id), MANAGER)
        with pytest.raises(TaskNotOpen):
            router.submit(
                db, TaskAbandonRequested(task_id=task_id, reason="x"), MANAGER
            )


def test_complete_requires_open_task(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        router.submit(
            db, TaskAbandonRequested(task_id=task_id, reason="no longer"), OWNER
        )
        with pytest.raises(TaskNotOpen):
            router.submit(db, TaskCompleteRequested(task_id=task_id), MANAGER)
        assert db.get_one(TaskRow, task_id).state == "abandoned"


def test_project_abandon_abandons_open_tasks(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        active, _ready, done = add_tasks(
            db, router, project_id, "Active", "Ready", "Done"
        )
        start_step(db, router, project_id, task_id=active)
        router.submit(db, TaskCompleteRequested(task_id=done), MANAGER)
        router.submit(
            db, ProjectAbandonRequested(project_id=project_id, reason="stop"), OWNER
        )
        states = {t.title: t.state for t in db.scalars(select(TaskRow))}
        assert states == {
            "Active": "abandoned",
            "Ready": "abandoned",
            "Done": "done",
            "Clean up design documents": "abandoned",
        }
        types = [
            f.type
            for f in db.scalars(select(FactRow).order_by(FactRow.id))
            if f.type in {"TaskAbandoned", "ProjectAbandoned"}
        ]
        assert types == ["TaskAbandoned"] * 3 + ["ProjectAbandoned"]
