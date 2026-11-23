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
    TaskPrRecorded,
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


def test_plan_accepted_and_pr_recorded_and_completed(engine, router):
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
        append_fact(
            db,
            TaskPrRecorded(task_id=task_id, pr_number=7, pr_url="https://x/pull/7"),
            project_id,
            task_id,
        )
        assert (task.pr_number, task.pr_url) == (7, "https://x/pull/7")
        router.submit(
            db,
            TaskCompleteRequested(task_id=task_id, pr_number=7, touched_core=True),
            MANAGER,
        )
        assert task.state == "done"
        completed = db.scalars(
            select(FactRow).where(FactRow.type == "TaskCompleted")
        ).one()
        assert completed.payload == {
            "task_id": task_id,
            "pr_number": 7,
            "touched_core": True,
        }


def test_abandon_closes_open_pr(engine, router, github):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        with_pr, without_pr = add_tasks(db, router, project_id, "With", "Without")
        start_step(db, router, project_id, task_id=with_pr)
        append_fact(
            db,
            TaskPrRecorded(task_id=with_pr, pr_number=7, pr_url="u"),
            project_id,
            with_pr,
        )
        router.submit(
            db, TaskAbandonRequested(task_id=with_pr, reason="no longer"), MANAGER
        )
        assert github.closed == [("robbie-sp/robot", 7)]
        assert db.get_one(TaskRow, with_pr).state == "abandoned"
        abandoned = db.scalars(
            select(FactRow).where(FactRow.type == "TaskAbandoned")
        ).one()
        assert abandoned.payload == {
            "task_id": with_pr,
            "reason": "no longer",
            "by": "manager:development",
        }
        router.submit(
            db, TaskAbandonRequested(task_id=without_pr, reason="owner says"), OWNER
        )
        assert github.closed == [("robbie-sp/robot", 7)]
        assert db.get_one(TaskRow, without_pr).state == "abandoned"
        last = db.scalars(
            select(FactRow)
            .where(FactRow.type == "TaskAbandoned")
            .order_by(FactRow.id.desc())
            .limit(1)
        ).one()
        assert last.payload["by"] == "owner"


def test_abandon_requires_open_task(engine, router, github):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        router.submit(
            db,
            TaskCompleteRequested(task_id=task_id, pr_number=1, touched_core=False),
            MANAGER,
        )
        with pytest.raises(TaskNotOpen):
            router.submit(
                db, TaskAbandonRequested(task_id=task_id, reason="x"), MANAGER
            )
        assert github.closed == []


def test_project_abandon_abandons_open_tasks_and_closes_prs(engine, router, github):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        active, _ready, done = add_tasks(
            db, router, project_id, "Active", "Ready", "Done"
        )
        start_step(db, router, project_id, task_id=active)
        append_fact(
            db,
            TaskPrRecorded(task_id=active, pr_number=3, pr_url="u"),
            project_id,
            active,
        )
        router.submit(
            db,
            TaskCompleteRequested(task_id=done, pr_number=2, touched_core=False),
            MANAGER,
        )
        router.submit(
            db, ProjectAbandonRequested(project_id=project_id, reason="stop"), OWNER
        )
        assert github.closed == [("robbie-sp/robot", 3)]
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
