import pytest
from sqlalchemy import select
from work_support import MANAGER, OWNER, add_tasks, create_project, start_step

from core.db import transaction
from core.history import FactContext, FactRow
from core.policy import ScopeDenied
from core.work import (
    ProjectAbandonRequested,
    ProjectCompleteRequested,
    ProjectCreateRequested,
    ProjectRow,
    TaskRow,
    project_is_active,
)

ECHO = FactContext(principal="manager:echo", app="echo")


def test_project_created_holds_only_core_fields(engine, router):
    subject = {"anything": ["the app's", 1]}
    with transaction(engine) as db:
        router.submit(
            db,
            ProjectCreateRequested(
                title="Echoes", goal="Echo", subject=subject, owner_note_id=None
            ),
            ECHO,
        )
        project_id = db.scalars(select(ProjectRow.id)).one()
        assert db.get_one(FactRow, project_id).type == "ProjectCreateRequested"
        created = db.scalars(
            select(FactRow).where(FactRow.type == "ProjectCreated")
        ).one()
        assert created.payload == {
            "project_id": project_id,
            "title": "Echoes",
            "goal": "Echo",
            "subject": subject,
        }
        project = db.get_one(ProjectRow, project_id)
        assert (
            project.app,
            project.title,
            project.goal,
            project.state,
            project.consecutive_failures,
        ) == ("echo", "Echoes", "Echo", "active", 0)
        assert not {"slug", "repo", "base_branch"} & set(
            ProjectRow.__table__.columns.keys()
        )
        assert db.scalars(select(TaskRow)).all() == []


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
