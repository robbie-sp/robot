import sqlite3

from github_support import FailingPrTool, open_pr
from sqlalchemy import select
from work_support import MANAGER, add_tasks, append_fact, create_project, start_step

from core import sources
from core.db import transaction
from core.history import FactContext, FactRow, payload_of
from core.policy import Policy
from core.route import Router
from core.sources import (
    SELF_ECHO_MARKER,
    ItemArrived,
    ItemRow,
    ItemsHandled,
    ItemsMarkHandledRequested,
    seed_owner,
    sweep,
)
from core.work import ProjectRow, TaskPrRecorded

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
            f"{REPO}#{number}:merged",
        )


def test_sweep_keeps_same_pr_number_in_two_repos(
    engine, router, tool, fake_github, tmp_path
):
    other_repo = "robbie-sp/other"
    fake_github.create_repo(other_repo, {"README.md": "hello\n"})
    numbers = {}
    with transaction(engine) as db:
        for repo, slug in ((REPO, "first"), (other_repo, "second")):
            project_id = create_project(db, router, slug)
            db.get_one(ProjectRow, project_id).repo = repo
            (task_id,) = add_tasks(db, router, project_id, "One")
            start_step(db, router, project_id, task_id=task_id)
            numbers[repo] = open_pr(
                fake_github, tool, repo, tmp_path / slug, "dev/p/1-one", {"x": "x"}
            )
            append_fact(
                db,
                TaskPrRecorded(task_id=task_id, pr_number=numbers[repo], pr_url="u"),
                project_id,
                task_id,
            )
            fake_github.merge_on_github(repo, numbers[repo], "robbie-sp")
    assert numbers[REPO] == numbers[other_repo]
    with transaction(engine) as db:
        assert sweep(db, tool) == 2

        assert sorted(
            item.external_id for item in db.scalars(select(ItemRow))
        ) == sorted(f"{repo}#{numbers[repo]}:merged" for repo in numbers)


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


def test_sweep_skips_a_pr_whose_read_fails(engine, two_pr_tasks, tool, fake_github):
    (failing_task, failing), (ok_task, ok) = two_pr_tasks
    fake_github.add_comment(REPO, failing, "alice", "lost for now")
    fake_github.add_comment(REPO, ok, "alice", "arrives")
    with transaction(engine) as db:
        assert sweep(db, FailingPrTool(tool, {failing})) == 1

        ((_, item),) = arrived(db)
        assert isinstance(item, ItemArrived)
        assert (item.task_id, item.body) == (ok_task, "arrives")
    with transaction(engine) as db:
        assert sweep(db, tool) == 1
        _, late = arrived(db)[-1]
        assert isinstance(late, ItemArrived)
        assert late.task_id == failing_task


def test_sweep_reads_github_before_writing(engine, pr_task, tool, fake_github):
    """Reading GitHub holds no write lock: another writer gets in meanwhile."""
    _, _, number = pr_task
    fake_github.add_comment(REPO, number, "alice", "hi")
    db_path = engine.url.database
    writes_during_read = []

    class WriteProbingTool(FailingPrTool):
        def pr_comments(self, repo, number):
            other = sqlite3.connect(db_path, timeout=0)
            try:
                other.execute("BEGIN IMMEDIATE")
                other.execute("ROLLBACK")
                writes_during_read.append(True)
            except sqlite3.OperationalError:
                writes_during_read.append(False)
            finally:
                other.close()
            return super().pr_comments(repo, number)

    router = Router(Policy())
    sources.register(router, WriteProbingTool(tool, set()))
    with transaction(engine) as db:
        router.submit(db, sources.SweepRequested(), SOURCES)

        assert db.scalars(select(ItemRow)).one().body == "hi"
    assert writes_during_read == [True]


def test_sweep_records_a_merge_without_merger_as_unknown(
    engine, pr_task, tool, fake_github
):
    _, _, number = pr_task
    fake_github.merge_on_github(REPO, number, None)
    with transaction(engine) as db:
        assert sweep(db, tool) == 1

        ((_, item),) = arrived(db)
        assert isinstance(item, ItemArrived)
        assert (item.kind, item.originator, item.verified, item.trust_level) == (
            "pr_merged",
            "unknown",
            False,
            "unknown",
        )
