import pytest
from sqlalchemy import select
from work_support import MANAGER, OWNER, add_tasks, create_project, start_step

from core.db import transaction
from core.history import FactRow
from core.policy import ScopeDenied
from core.work import (
    ProjectAbandonRequested,
    ProjectCompleteRequested,
    ProjectRow,
    TaskRow,
    project_is_active,
    slugify,
)


def test_create_project_adds_cleanup_task_last(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        project = db.get_one(ProjectRow, project_id)
        assert (
            project.app,
            project.slug,
            project.title,
            project.goal,
            project.repo,
            project.base_branch,
            project.state,
            project.consecutive_failures,
        ) == (
            "development",
            "attended",
            "Attended Sessions",
            "Attend plan Steps",
            "robbie-sp/robot",
            "main",
            "active",
            0,
        )
        request = db.get_one(FactRow, project_id)
        assert request.type == "ProjectCreateRequested"
        (cleanup,) = db.scalars(select(TaskRow)).all()
        assert (cleanup.project_id, cleanup.task_type, cleanup.position) == (
            project_id,
            "cleanup",
            1,
        )
        assert cleanup.state == "ready"
        assert cleanup.title == "Clean up design documents"
        assert cleanup.description == (
            "Delete docs/projects/attended/ after moving what must last into code "
            "or long-lived documents."
        )
        created = db.scalars(select(FactRow).where(FactRow.type == "TaskCreated")).one()
        assert cleanup.id == created.id
        assert created.project_id == project_id


def test_project_is_active(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        assert project_is_active(db, project_id)
        assert not project_is_active(db, project_id + 1000)
        router.submit(db, ProjectCompleteRequested(project_id=project_id), MANAGER)
        assert db.get_one(ProjectRow, project_id).state == "done"
        assert not project_is_active(db, project_id)


def test_project_abandon_marks_project_abandoned(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        router.submit(
            db, ProjectAbandonRequested(project_id=project_id, reason="no"), OWNER
        )
        assert db.get_one(ProjectRow, project_id).state == "abandoned"
        assert not project_is_active(db, project_id)
        states = set(db.scalars(select(TaskRow.state)))
        assert states == {"abandoned"}


def test_project_abandon_is_out_of_scope_for_core_principals(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        with pytest.raises(ScopeDenied):
            router.submit(
                db,
                ProjectAbandonRequested(project_id=project_id, reason="no"),
                MANAGER.model_copy(update={"principal": "core:work"}),
            )


def test_activity_follows_facts(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        created_at = db.get_one(ProjectRow, project_id).last_activity_at
        add_tasks(db, router, project_id, "One")
        start_step(db, router, project_id)
        assert db.get_one(ProjectRow, project_id).last_activity_at > created_at


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Session console", "session-console"),
        ("  Fix: the (weird) bug!! ", "fix-the-weird-bug"),
        ("Ünïcode & spaces", "n-code-spaces"),
        ("", "fallback-1"),
        ("日本語のタイトル", "fallback-1"),
    ],
)
def test_slugify(text, expected):
    assert slugify(text, "fallback-1") == expected


def test_slugify_truncates_without_trailing_hyphen():
    assert slugify("abcd efgh", "x", max_len=5) == "abcd"
    assert len(slugify("word " * 30, "x")) <= 40
