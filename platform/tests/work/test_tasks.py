import pytest
from sqlalchemy import select
from work_support import (
    MANAGER,
    OWNER,
    add_tasks,
    apply_plan,
    create_bare_project,
    create_project,
    create_projectless_task,
    create_task,
    ordered,
    positions,
    start_step,
)

from core.db import transaction
from core.history import FactRow
from core.work import (
    ClosingTaskExists,
    ClosingTaskWithoutProject,
    CreateOp,
    PlanChange,
    ProjectAbandonRequested,
    ProjectCompleteRequested,
    ProjectRow,
    TaskAbandonRequested,
    TaskBlockRequested,
    TaskCompleteRequested,
    TaskCreateRequested,
    TaskNotBlocked,
    TaskNotOpen,
    TaskRow,
    TaskTypeInvalid,
    TaskUnblockRequested,
    TaskWithoutProject,
)


def test_closing_task_stays_last(engine, router):
    with transaction(engine) as db:
        project_id = create_bare_project(db, router)
        first = create_task(db, router, project_id, "First")
        closing = create_task(
            db, router, project_id, "Close", task_type="project_review", closing=True
        )
        second = create_task(db, router, project_id, "Second")
        apply_plan(
            db,
            router,
            project_id,
            PlanChange(
                ops=[
                    CreateOp(
                        op="create",
                        task_type="build",
                        title="Third",
                        description="Third.",
                        after=None,
                    )
                ]
            ),
        )
        (third,) = db.scalars(select(TaskRow.id).where(TaskRow.title == "Third"))
        assert [task_id for task_id, _ in ordered(db, project_id)] == [
            first,
            second,
            third,
            closing,
        ]
        assert positions(db, project_id) == [1, 2, 3, 4]
        assert [
            t.closing for t in db.scalars(select(TaskRow).order_by(TaskRow.id))
        ] == [
            False,
            True,
            False,
            False,
        ]
        created = db.scalars(select(FactRow).where(FactRow.id == closing)).one()
        assert created.payload == {
            "project_id": project_id,
            "task_type": "project_review",
            "title": "Close",
            "description": "Close.",
            "position": 2,
            "closing": True,
        }
        assert created.project_id == project_id


def test_second_closing_task_rejected(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        with pytest.raises(ClosingTaskExists, match="already has a closing Task"):
            create_task(
                db,
                router,
                project_id,
                "Again",
                task_type="project_review",
                closing=True,
            )
        assert len(db.scalars(select(TaskRow)).all()) == 1


def test_undeclared_task_type_rejected(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        with pytest.raises(TaskTypeInvalid, match="'chore'"):
            create_task(db, router, project_id, "Echo", task_type="chore")
        with pytest.raises(TaskTypeInvalid, match="'chore'"):
            apply_plan(
                db,
                router,
                project_id,
                PlanChange(
                    ops=[
                        CreateOp(
                            op="create",
                            task_type="chore",
                            title="Echo",
                            description="Echo.",
                            after=None,
                        )
                    ]
                ),
            )
        assert len(db.scalars(select(TaskRow)).all()) == 1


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


def test_block_on_app(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        start_step(db, router, project_id, task_id=task_id)
        router.submit(
            db,
            TaskBlockRequested(task_id=task_id, blocked_on="app", reason="app asks"),
            MANAGER,
        )
        task = db.get_one(TaskRow, task_id)
        assert (task.state, task.blocked_on, task.blocked_reason) == (
            "blocked",
            "app",
            "app asks",
        )
        blocked = db.scalars(select(FactRow).where(FactRow.type == "TaskBlocked")).one()
        assert blocked.payload == {
            "task_id": task_id,
            "blocked_on": "app",
            "reason": "app asks",
        }


def test_projectless_task_has_no_position(engine, router):
    with transaction(engine) as db:
        task_id = create_projectless_task(db, router)
        task = db.get_one(TaskRow, task_id)
        assert (task.project_id, task.app, task.position, task.closing) == (
            None,
            "echo",
            None,
            False,
        )
        assert task.state == "ready"
        created = db.get_one(FactRow, task_id)
        assert created.payload == {
            "project_id": None,
            "task_type": "chore",
            "title": "Echo",
            "description": "Echo.",
            "position": None,
            "closing": False,
        }
        assert (created.app, created.project_id) == ("echo", None)


def test_projectless_task_cannot_be_closing(engine, router):
    with transaction(engine) as db:
        with pytest.raises(ClosingTaskWithoutProject):
            create_projectless_task(db, router, closing=True)
        assert db.scalars(select(TaskRow)).all() == []


def test_task_without_project_refused_when_manifest_requires_one(engine, router):
    with transaction(engine) as db:
        with pytest.raises(TaskWithoutProject, match="development"):
            router.submit(
                db,
                TaskCreateRequested(
                    project_id=None, task_type="build", title="T", description="T."
                ),
                OWNER,
            )
        assert db.scalars(select(TaskRow)).all() == []
        assert (
            db.scalars(select(FactRow).where(FactRow.type == "TaskCreated")).all() == []
        )


def test_projectless_task_type_checked_against_its_app(engine, router):
    with transaction(engine) as db:
        with pytest.raises(TaskTypeInvalid, match="'build'"):
            create_projectless_task(db, router, task_type="build")
        assert db.scalars(select(TaskRow)).all() == []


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


def test_completed(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        task = db.get_one(TaskRow, task_id)
        start_step(db, router, project_id, task_id=task_id)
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
            "Project review: refactor and pitfalls": "abandoned",
        }
        types = [
            f.type
            for f in db.scalars(select(FactRow).order_by(FactRow.id))
            if f.type in {"TaskAbandoned", "ProjectAbandoned"}
        ]
        assert types == ["TaskAbandoned"] * 3 + ["ProjectAbandoned"]


def fact_types_of(db, name):
    return db.scalars(select(FactRow.type).where(FactRow.type == name)).all()


def test_task_on_a_done_project_reopens_it_first(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        router.submit(db, ProjectCompleteRequested(project_id=project_id), MANAGER)
        mark = db.scalars(select(FactRow.id).order_by(FactRow.id.desc())).first()
        create_task(db, router, project_id, "Late")
        types = [
            t
            for t in db.scalars(
                select(FactRow.type).where(FactRow.id > mark).order_by(FactRow.id)
            )
            if t in ("ProjectReopened", "TaskCreated")
        ]
        assert types == ["ProjectReopened", "TaskCreated"]
        assert db.get_one(ProjectRow, project_id).state == "active"
        create_task(db, router, project_id, "Another")
        assert len(fact_types_of(db, "ProjectReopened")) == 1


def test_closing_task_on_a_done_project_does_not_reopen_it(engine, router):
    with transaction(engine) as db:
        project_id = create_bare_project(db, router)
        router.submit(db, ProjectCompleteRequested(project_id=project_id), MANAGER)
        create_task(
            db, router, project_id, "Close", task_type="project_review", closing=True
        )
        assert fact_types_of(db, "ProjectReopened") == []
