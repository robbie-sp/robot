from sqlalchemy import select
from work_support import MANAGER

from core import sources
from core.db import transaction
from core.history import FactContext, FactRow, payload_of
from core.sources import (
    SELF_ECHO_MARKER,
    ItemArrived,
    ItemRow,
    ItemsHandled,
    ItemsMarkHandledRequested,
    seed_owner,
    sweep,
)

REPO = "robbie-sp/robot"
SOURCES = FactContext(principal="core:sources")


def arrived(db):
    return [
        (row, payload_of(row))
        for row in db.scalars(
            select(FactRow).where(FactRow.type == "ItemArrived").order_by(FactRow.id)
        )
    ]


def test_open_pr_tasks(engine, pr_task):
    _, task_id, _ = pr_task
    with transaction(engine) as db:
        assert [task.id for task in sources.open_pr_tasks(db)] == [task_id]


def test_sweep_creates_items_with_trust(engine, pr_task, tool, fake_github):
    project_id, task_id, number = pr_task
    fake_github.add_comment(REPO, number, "robbie-sp", "owner says")
    fake_github.add_comment(
        REPO, number, "stranger", "stranger says", "review_comment", path="x", line=2
    )
    with transaction(engine) as db:
        seed_owner(db, "robbie-sp")

        assert sweep(db, tool) == 2

        (owner_fact, owner), (stranger_fact, stranger) = arrived(db)
        assert isinstance(owner, ItemArrived)
        assert isinstance(stranger, ItemArrived)
        assert (owner.channel, owner.kind, owner.originator) == (
            "github",
            "pr_comment",
            "robbie-sp",
        )
        assert (owner.trust_level, owner.verified, owner.handled) == (
            "internal",
            True,
            False,
        )
        assert (owner.project_id, owner.task_id) == (project_id, task_id)
        assert (stranger.trust_level, stranger.path, stranger.line) == (
            "unknown",
            "x",
            2,
        )
        assert (owner_fact.principal, owner_fact.project_id, owner_fact.task_id) == (
            "core:sources",
            project_id,
            task_id,
        )
        assert owner_fact.app == "development"
        item = db.get_one(ItemRow, owner_fact.id)
        assert (item.body, item.trust_level, item.handled, item.task_id) == (
            "owner says",
            "internal",
            False,
            task_id,
        )
        assert item.external_id == owner.external_id
        assert db.get_one(ItemRow, stranger_fact.id).path == "x"


def test_sweep_dedupes_items(engine, pr_task, tool, fake_github):
    _, _, number = pr_task
    fake_github.add_comment(REPO, number, "alice", "one")
    fake_github.add_comment(REPO, number, "alice", "two")
    with transaction(engine) as db:
        assert sweep(db, tool) == 2
        assert sweep(db, tool) == 0
        assert len(arrived(db)) == 2
    fake_github.add_comment(REPO, number, "alice", "three")
    with transaction(engine) as db:
        assert sweep(db, tool) == 1
        assert len(arrived(db)) == 3


def test_sweep_merged_state_item(engine, pr_task, tool, fake_github):
    _, _, number = pr_task
    fake_github.merge_on_github(REPO, number, "robbie-sp")
    with transaction(engine) as db:
        seed_owner(db, "robbie-sp")

        assert sweep(db, tool) == 1

        ((_, item),) = arrived(db)
        assert isinstance(item, ItemArrived)
        assert (item.kind, item.trust_level, item.external_id) == (
            "pr_merged",
            "internal",
            f"pr:{number}:merged",
        )


def test_unverified_closed_item_is_unknown(engine, pr_task, tool, fake_github):
    _, _, number = pr_task
    fake_github.close_on_github(REPO, number)
    with transaction(engine) as db:
        seed_owner(db, "robbie-sp")

        sweep(db, tool)

        ((_, item),) = arrived(db)
        assert isinstance(item, ItemArrived)
        assert (item.kind, item.verified, item.trust_level) == (
            "pr_closed",
            False,
            "unknown",
        )


def test_self_echo_marked_handled(engine, pr_task, tool, fake_github):
    _, _, number = pr_task
    fake_github.add_comment(REPO, number, "robbie-sp", f"{SELF_ECHO_MARKER} done")
    fake_github.add_comment(REPO, number, "robbie-sp", "real")
    with transaction(engine) as db:
        sweep(db, tool)

        echo, real = db.scalars(select(ItemRow).order_by(ItemRow.id))
        assert (echo.handled, real.handled) == (True, False)
        ((_, fact), _) = arrived(db)
        assert isinstance(fact, ItemArrived)
        assert fact.handled


def test_sweep_ignores_tasks_without_open_pr(engine, router, tool, fake_github):
    with transaction(engine) as db:
        assert sweep(db, tool) == 0


def test_sweep_request_handler(engine, router, pr_task, fake_github):
    _, _, number = pr_task
    fake_github.add_comment(REPO, number, "alice", "hi")
    with transaction(engine) as db:
        outcome = router.submit(db, sources.SweepRequested(), SOURCES)
        assert outcome == "allowed"
        assert db.scalars(select(ItemRow)).one().body == "hi"


def test_mark_handled(engine, router, pr_task, tool, fake_github):
    _, _, number = pr_task
    fake_github.add_comment(REPO, number, "alice", "one")
    fake_github.add_comment(REPO, number, "alice", "two")
    with transaction(engine) as db:
        sweep(db, tool)
        first, second = db.scalars(select(ItemRow).order_by(ItemRow.id))

        router.submit(db, ItemsMarkHandledRequested(item_ids=[first.id]), MANAGER)

        assert (first.handled, second.handled) == (True, False)
        handled = db.scalars(
            select(FactRow).where(FactRow.type == "ItemsHandled")
        ).one()
        assert payload_of(handled) == ItemsHandled(item_ids=[first.id])
