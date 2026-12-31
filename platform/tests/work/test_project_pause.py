import pytest
from sqlalchemy import select
from work_support import (
    MANAGER,
    OWNER,
    create_bare_project,
    create_task,
)

from core.db import transaction
from core.history import FactRow
from core.policy import ScopeDenied
from core.work import (
    ProjectAbandonRequested,
    ProjectCompleteRequested,
    ProjectNotActive,
    ProjectPauseRequested,
    ProjectRow,
    ProjectUnpauseRequested,
)


@pytest.fixture
def db(engine):
    with transaction(engine) as db:
        yield db


def pause(db, router, project_id, who=OWNER):
    router.submit(db, ProjectPauseRequested(project_id=project_id), who)


def unpause(db, router, project_id, who=OWNER):
    router.submit(db, ProjectUnpauseRequested(project_id=project_id), who)


def complete(db, router, project_id):
    router.submit(db, ProjectCompleteRequested(project_id=project_id), MANAGER)


def abandon(db, router, project_id):
    router.submit(db, ProjectAbandonRequested(project_id=project_id, reason="x"), OWNER)


def pause_facts(db):
    types = ("ProjectPaused", "ProjectUnpaused")
    facts = select(FactRow.type).where(FactRow.type.in_(types))
    return list(db.scalars(facts.order_by(FactRow.id)))


def test_a_project_starts_unpaused(db, router):
    assert not db.get_one(ProjectRow, create_bare_project(db, router)).paused


def test_pausing_keeps_the_project_active_and_ranked(db, router):
    first, second = (create_bare_project(db, router, slug=s) for s in "ab")
    pause(db, router, first)
    project = db.get_one(ProjectRow, first)
    assert (project.paused, project.state, project.rank) == (True, "active", 1)
    assert not db.get_one(ProjectRow, second).paused


def test_unpausing_ends_the_pause(db, router):
    project_id = create_bare_project(db, router)
    pause(db, router, project_id)
    unpause(db, router, project_id)
    assert not db.get_one(ProjectRow, project_id).paused


def test_a_repeated_pause_or_unpause_records_nothing(db, router):
    project_id = create_bare_project(db, router)
    unpause(db, router, project_id)
    assert pause_facts(db) == []
    pause(db, router, project_id)
    pause(db, router, project_id)
    assert pause_facts(db) == ["ProjectPaused"]


@pytest.mark.parametrize("finish", [complete, abandon])
def test_finishing_ends_the_pause(db, router, finish):
    project_id = create_bare_project(db, router)
    pause(db, router, project_id)
    finish(db, router, project_id)
    assert not db.get_one(ProjectRow, project_id).paused


def test_a_reopened_project_is_not_paused(db, router):
    project_id = create_bare_project(db, router)
    pause(db, router, project_id)
    complete(db, router, project_id)
    create_task(db, router, project_id, "Late")
    project = db.get_one(ProjectRow, project_id)
    assert (project.state, project.paused) == ("active", False)


@pytest.mark.parametrize("change", [pause, unpause])
@pytest.mark.parametrize("finish", [complete, abandon])
def test_a_finished_project_is_refused(db, router, change, finish):
    project_id = create_bare_project(db, router)
    finish(db, router, project_id)
    with pytest.raises(ProjectNotActive, match="not active"):
        change(db, router, project_id)


@pytest.mark.parametrize("change", [pause, unpause])
def test_a_missing_project_is_refused(db, router, change):
    with pytest.raises(ProjectNotActive, match="does not exist"):
        change(db, router, 9999)


@pytest.mark.parametrize("change", [pause, unpause])
def test_only_the_owner_pauses(db, router, change):
    project_id = create_bare_project(db, router)
    with pytest.raises(ScopeDenied):
        change(db, router, project_id, who=MANAGER)
