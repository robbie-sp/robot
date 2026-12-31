import pytest
from pydantic import ValidationError
from sqlalchemy import select
from work_support import MANAGER, OWNER, create_bare_project, create_task

from core.db import transaction
from core.history import FactRow
from core.policy import ScopeDenied
from core.work import (
    ProjectAbandonRequested,
    ProjectCompleteRequested,
    ProjectRankInvalid,
    ProjectRankRequested,
    ProjectRow,
)


@pytest.fixture
def db(engine):
    with transaction(engine) as db:
        yield db


@pytest.fixture
def projects(db, router):
    """The ids of four active Projects, a to d, ranked 1 to 4."""
    return [create_bare_project(db, router, slug=slug) for slug in "abcd"]


def ranking(db):
    """The (rank, id) pairs of every ranked Project, highest first."""
    ranked = select(ProjectRow).where(ProjectRow.rank.is_not(None))
    return [(p.rank, p.id) for p in db.scalars(ranked.order_by(ProjectRow.rank))]


def rank(db, router, project_id, to, who=OWNER):
    router.submit(db, ProjectRankRequested(project_id=project_id, rank=to), who)


def complete(db, router, project_id):
    router.submit(db, ProjectCompleteRequested(project_id=project_id), MANAGER)


def abandon(db, router, project_id):
    router.submit(db, ProjectAbandonRequested(project_id=project_id, reason="x"), OWNER)


def ranked_facts(db):
    facts = db.scalars(select(FactRow).where(FactRow.type == "ProjectRanked"))
    return [fact.payload for fact in facts]


def test_a_new_project_takes_the_bottom_rank(db, projects):
    assert ranking(db) == list(enumerate(projects, start=1))


@pytest.mark.parametrize(
    ("moved", "to", "expected"),
    [(3, 1, "dabc"), (0, 4, "bcda"), (2, 2, "acbd"), (1, 3, "acbd"), (1, 99, "acdb")],
)
def test_a_move_shifts_the_projects_between(  # noqa: PLR0913
    db, router, projects, *, moved, to, expected
):
    rank(db, router, projects[moved], to)
    by_slug = dict(zip("abcd", projects, strict=True))
    assert ranking(db) == [
        (place, by_slug[slug]) for place, slug in enumerate(expected, start=1)
    ]


def test_the_fact_records_the_place_taken(db, router, projects):
    rank(db, router, projects[0], 99)
    assert ranked_facts(db) == [{"project_id": projects[0], "rank": 4}]


def test_a_move_to_the_same_rank_records_nothing(db, router, projects):
    rank(db, router, projects[1], 2)
    assert ranked_facts(db) == []


def test_a_move_is_not_activity(db, router, projects):
    before = db.get_one(ProjectRow, projects[3]).last_activity_at
    rank(db, router, projects[3], 1)
    assert db.get_one(ProjectRow, projects[3]).last_activity_at == before


@pytest.mark.parametrize("finish", [complete, abandon])
def test_a_finished_project_gives_up_its_rank(db, router, projects, finish):
    a, b, c, d = projects
    finish(db, router, b)
    assert ranking(db) == [(1, a), (2, c), (3, d)]


def test_abandoning_a_done_project_leaves_the_ranking(db, router, projects):
    a, b, c, d = projects
    complete(db, router, b)
    abandon(db, router, b)
    assert ranking(db) == [(1, a), (2, c), (3, d)]


def test_a_reopened_project_takes_the_bottom_rank(db, router, projects):
    a, b, c, d = projects
    complete(db, router, a)
    create_task(db, router, a, "Late")
    assert ranking(db) == [(1, b), (2, c), (3, d), (4, a)]


@pytest.mark.parametrize("finish", [complete, abandon])
def test_a_finished_project_cannot_be_ranked(db, router, projects, finish):
    finish(db, router, projects[0])
    with pytest.raises(ProjectRankInvalid, match="not active"):
        rank(db, router, projects[0], 1)


def test_a_missing_project_cannot_be_ranked(db, router):
    with pytest.raises(ProjectRankInvalid, match="does not exist"):
        rank(db, router, 9999, 1)


def test_a_rank_starts_at_one():
    with pytest.raises(ValidationError):
        ProjectRankRequested(project_id=1, rank=0)


def test_only_the_owner_ranks(db, router, projects):
    with pytest.raises(ScopeDenied):
        rank(db, router, projects[1], 1, who=MANAGER)
