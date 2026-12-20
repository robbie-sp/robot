import pytest
from sqlalchemy import select
from work_support import MANAGER, OWNER, add_tasks, create_project, start_step

from core.db import transaction
from core.history import FactContext, FactRow, append
from core.policy import ScopeDenied
from core.work import (
    ProjectAbandonRequested,
    ProjectCompleteRequested,
    ProjectCreateRequested,
    ProjectReopened,
    ProjectReviseInvalid,
    ProjectReviseRequested,
    ProjectRow,
    TaskRow,
    active_project_app,
    noteable_project_app,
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


def test_active_project_app(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        assert active_project_app(db, project_id) == "development"
        assert active_project_app(db, project_id + 1000) is None
        router.submit(db, ProjectCompleteRequested(project_id=project_id), MANAGER)
        assert db.get_one(ProjectRow, project_id).state == "done"
        assert active_project_app(db, project_id) is None


def test_project_abandon_marks_project_abandoned(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        router.submit(
            db, ProjectAbandonRequested(project_id=project_id, reason="no"), OWNER
        )
        assert db.get_one(ProjectRow, project_id).state == "abandoned"
        assert active_project_app(db, project_id) is None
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


def revise(db, router, project_id, title, goal, **context):
    who = context.get("who", OWNER)
    router.submit(
        db,
        ProjectReviseRequested(project_id=project_id, title=title, goal=goal),
        who,
    )


def revised_facts(db):
    return db.scalars(select(FactRow).where(FactRow.type == "ProjectRevised")).all()


def test_revise_emits_revised_and_projects_it(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        before = db.get_one(ProjectRow, project_id).last_activity_at
        revise(db, router, project_id, "New title", "New goal")
        (fact,) = revised_facts(db)
        assert fact.payload == {
            "project_id": project_id,
            "title": "New title",
            "goal": "New goal",
        }
        project = db.get_one(ProjectRow, project_id)
        assert (project.title, project.goal) == ("New title", "New goal")
        assert project.last_activity_at > before


def test_revise_changes_one_field(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        goal = db.get_one(ProjectRow, project_id).goal
        revise(db, router, project_id, "Only title", goal)
        project = db.get_one(ProjectRow, project_id)
        assert (project.title, project.goal) == ("Only title", goal)


def test_revise_trims_whitespace(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        revise(db, router, project_id, "  T  ", "\n G \n")
        project = db.get_one(ProjectRow, project_id)
        assert (project.title, project.goal) == ("T", "G")


@pytest.mark.parametrize(("title", "goal"), [("  ", "g"), ("t", ""), ("", " ")])
def test_revise_rejects_empty_values(engine, router, title, goal):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        with pytest.raises(ProjectReviseInvalid):
            revise(db, router, project_id, title, goal)


def test_revise_rejects_missing_project(engine, router):
    with transaction(engine) as db, pytest.raises(ProjectReviseInvalid):
        revise(db, router, 9999, "t", "g")


def test_revise_rejects_non_active_project(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        router.submit(
            db, ProjectAbandonRequested(project_id=project_id, reason="no"), OWNER
        )
        with pytest.raises(ProjectReviseInvalid):
            revise(db, router, project_id, "t", "g")


def test_revise_unchanged_emits_nothing(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        project = db.get_one(ProjectRow, project_id)
        title, goal, at = project.title, project.goal, project.last_activity_at
        revise(db, router, project_id, f" {title} ", goal)
        assert revised_facts(db) == []
        assert db.get_one(ProjectRow, project_id).last_activity_at == at


def test_revise_is_out_of_scope_for_managers(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        with pytest.raises(ScopeDenied):
            revise(db, router, project_id, "t", "g", who=MANAGER)


def complete(db, router, project_id):
    router.submit(db, ProjectCompleteRequested(project_id=project_id), MANAGER)


def test_noteable_project_app(engine, router):
    with transaction(engine) as db:
        active = create_project(db, router)
        done = create_project(db, router, slug="done")
        gone = create_project(db, router, slug="gone")
        complete(db, router, done)
        router.submit(db, ProjectAbandonRequested(project_id=gone, reason="x"), OWNER)
        assert noteable_project_app(db, active) == "development"
        assert noteable_project_app(db, done) == "development"
        assert noteable_project_app(db, gone) is None
        assert noteable_project_app(db, 9999) is None


def test_revise_done_project_keeps_it_done(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        complete(db, router, project_id)
        revise(db, router, project_id, "Late title", "Late goal")
        (fact,) = revised_facts(db)
        assert fact.payload["title"] == "Late title"
        project = db.get_one(ProjectRow, project_id)
        assert (project.id, project.state, project.title) == (
            project_id,
            "done",
            "Late title",
        )


def test_revise_abandoned_project_names_the_allowed_states(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        router.submit(
            db, ProjectAbandonRequested(project_id=project_id, reason="no"), OWNER
        )
        with pytest.raises(ProjectReviseInvalid, match="active or done"):
            revise(db, router, project_id, "t", "g")
        assert revised_facts(db) == []


def test_reopened_projects_active(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        complete(db, router, project_id)
        at = db.get_one(ProjectRow, project_id).last_activity_at
        append(
            db,
            ProjectReopened(project_id=project_id),
            FactContext(
                principal="core:work", app="development", project_id=project_id
            ),
        )
        project = db.get_one(ProjectRow, project_id)
        assert project.state == "active"
        assert project.last_activity_at > at
