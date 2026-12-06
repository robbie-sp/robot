import sqlite3
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace

from reader_support import (
    RaisingReader,
    StubReader,
    assert_meets_reader_contract,
    batch,
    raw,
)
from sqlalchemy import select
from work_support import MANAGER

from core import sources
from core.db import transaction
from core.history import FactContext, FactRow, payload_of
from core.policy import Policy, seed_owner
from core.route import Router
from core.sources import (
    SELF_ECHO_MARKER,
    ItemArrived,
    ItemRow,
    ItemsHandled,
    ItemsMarkHandledRequested,
    SweepHealth,
    SweepRequested,
    SweepResult,
    installed_readers,
    run_sweep,
    sweep,
)
from core.sources.sweep import read_all

SOURCES = FactContext(principal="core:sources")


def arrived(db):
    return [
        (row, payload_of(row))
        for row in db.scalars(
            select(FactRow).where(FactRow.type == "ItemArrived").order_by(FactRow.id)
        )
    ]


def routed(services, *readers):
    router = Router(Policy())
    sources.register(router, readers, services)
    return router


def test_sweep_creates_items_with_trust(engine, services):
    reader = StubReader(
        [
            batch(
                raw("c1", "owner says", "robbie-sp"),
                raw("c2", "stranger says", "stranger", path="x", line=2),
            )
        ]
    )
    with transaction(engine) as db:
        seed_owner(db, "robbie-sp")

        assert sweep(db, [reader], services) == 2

        (owner_fact, owner), (stranger_fact, stranger) = arrived(db)
        assert isinstance(owner, ItemArrived)
        assert isinstance(stranger, ItemArrived)
        assert (owner.channel, owner.kind, owner.originator) == (
            "github",
            "comment",
            "robbie-sp",
        )
        assert (owner.trust_level, owner.verified, owner.handled) == (
            "internal",
            True,
            False,
        )
        assert (owner.project_id, owner.task_id) == (5, 6)
        assert (stranger.trust_level, stranger.path, stranger.line) == (
            "unknown",
            "x",
            2,
        )
        assert (owner_fact.principal, owner_fact.app) == ("core:sources", "stub")
        assert (owner_fact.project_id, owner_fact.task_id) == (5, 6)
        item = db.get_one(ItemRow, owner_fact.id)
        assert (item.body, item.trust_level, item.handled, item.task_id) == (
            "owner says",
            "internal",
            False,
            6,
        )
        assert item.external_id == "c1"
        assert db.get_one(ItemRow, stranger_fact.id).path == "x"


def test_item_without_project_or_task(engine, services):
    reader = StubReader([batch(raw("c1"), project_id=None, task_id=None)])
    with transaction(engine) as db:
        assert sweep(db, [reader], services) == 1

        ((fact, item),) = arrived(db)
        assert isinstance(item, ItemArrived)
        assert (item.project_id, item.task_id) == (None, None)
        assert (fact.project_id, fact.task_id) == (None, None)


def test_sweep_dedupes_items(engine, services):
    reader = StubReader([batch(raw("c1"), raw("c2"))])
    with transaction(engine) as db:
        assert sweep(db, [reader], services) == 2
        assert sweep(db, [reader], services) == 0
        assert len(arrived(db)) == 2
    reader.batches = [batch(raw("c1"), raw("c2"), raw("c3"))]
    with transaction(engine) as db:
        assert sweep(db, [reader], services) == 1
        assert len(arrived(db)) == 3


def test_item_channel_is_its_readers(engine, services):
    reader = StubReader([batch(raw("m1"))], channel="mail")
    with transaction(engine) as db:
        sweep(db, [reader], services)

        ((_, item),) = arrived(db)
        assert isinstance(item, ItemArrived)
        assert (item.channel, item.trust_level) == ("mail", "unknown")


def test_self_echo_marked_handled(engine, services):
    reader = StubReader(
        [batch(raw("c1", f"{SELF_ECHO_MARKER} done"), raw("c2", "real"))]
    )
    with transaction(engine) as db:
        sweep(db, [reader], services)

        echo, real = db.scalars(select(ItemRow).order_by(ItemRow.id))
        assert (echo.handled, real.handled) == (True, False)
        ((_, fact), _) = arrived(db)
        assert isinstance(fact, ItemArrived)
        assert fact.handled


def test_failing_reader_does_not_stop_others(engine, services):
    ok = StubReader([batch(raw("c1", "arrives"))])
    router = routed(services, RaisingReader(), ok)
    with transaction(engine) as db:
        assert router.submit(db, SweepRequested(), SOURCES) == "allowed"

        ((_, item),) = arrived(db)
        assert isinstance(item, ItemArrived)
        assert item.body == "arrives"


def sweep_request_at(db):
    return db.scalars(select(FactRow.at).where(FactRow.type == "SweepRequested")).one()


def test_sweep_records_reader_errors_in_health(engine, services):
    ok = StubReader([batch(raw("c1", "arrives"))])
    router = routed(services, RaisingReader(), ok)
    with transaction(engine) as db:
        router.submit(db, SweepRequested(), SOURCES)

        assert [item.body for item in db.scalars(select(ItemRow))] == ["arrives"]
        requested_at = sweep_request_at(db)
    health = services.sweep_health
    assert (health.last_ok_at, health.last_error, health.last_error_at) == (
        None,
        "github: channel down",
        requested_at,
    )


def test_clean_sweep_records_ok_in_health(engine, services):
    router = routed(services, StubReader([batch(raw("c1"))]))
    with transaction(engine) as db:
        router.submit(db, SweepRequested(), SOURCES)

        requested_at = sweep_request_at(db)
    health = services.sweep_health
    assert (health.last_ok_at, health.last_error, health.last_error_at) == (
        requested_at,
        None,
        None,
    )


def test_sweep_health_keeps_the_last_error_after_an_ok_sweep():
    health = SweepHealth()
    failed_at = datetime(2026, 11, 28, 9, tzinfo=UTC)
    ok_at = datetime(2026, 11, 28, 10, tzinfo=UTC)

    health.record(["github: down", "mail: down"], failed_at)
    health.record([], ok_at)

    assert (health.last_ok_at, health.last_error, health.last_error_at) == (
        ok_at,
        "github: down; mail: down",
        failed_at,
    )


def test_sweep_health_is_failing_since_the_first_error_after_an_ok_sweep():
    health = SweepHealth()
    first, second, ok, third = (
        datetime(2026, 11, 28, hour, tzinfo=UTC) for hour in (9, 10, 11, 12)
    )

    health.record(["github: down"], first)
    health.record(["github: down"], second)
    assert health.failing_since == first
    health.record([], ok)
    assert health.failing_since is None
    health.record(["github: down"], third)
    assert health.failing_since == third


def test_sweep_request_reads_every_reader(engine, services):
    first = StubReader([batch(raw("c1", "one"))])
    second = StubReader([batch(raw("m1", "two"))], channel="mail")
    router = routed(services, first, second)
    with transaction(engine) as db:
        assert router.submit(db, SweepRequested(), SOURCES) == "allowed"

        assert [item.body for item in db.scalars(select(ItemRow))] == ["one", "two"]


def test_sweep_reads_before_writing(engine, services):
    """Reading holds no write lock: another writer gets in meanwhile."""
    db_path = engine.url.database
    writes_during_read = []

    class WriteProbingReader(StubReader):
        def read(self, db, services):
            other = sqlite3.connect(db_path, timeout=0)
            try:
                other.execute("BEGIN IMMEDIATE")
                other.execute("ROLLBACK")
                writes_during_read.append(True)
            except sqlite3.OperationalError:
                writes_during_read.append(False)
            finally:
                other.close()
            return super().read(db, services)

    router = routed(services, WriteProbingReader([batch(raw("c1"))]))
    with transaction(engine) as db:
        router.submit(db, SweepRequested(), SOURCES)

        assert db.scalars(select(ItemRow)).one().body == "hi"
    assert writes_during_read == [True]


def test_mark_handled(engine, services):
    router = routed(services)
    with transaction(engine) as db:
        sweep(db, [StubReader([batch(raw("c1"), raw("c2"))])], services)
        first, second = db.scalars(select(ItemRow).order_by(ItemRow.id))

        router.submit(db, ItemsMarkHandledRequested(item_ids=[first.id]), MANAGER)

        assert (first.handled, second.handled) == (True, False)
        handled = db.scalars(
            select(FactRow).where(FactRow.type == "ItemsHandled")
        ).one()
        assert payload_of(handled) == ItemsHandled(item_ids=[first.id])


def test_item_breaking_the_contract_is_dropped_and_reported(engine, services):
    reader = StubReader(
        [batch(raw("c1", originator=""), raw("", "no id"), raw("c3", "fine"))]
    )
    router = routed(services, reader)
    with transaction(engine) as db:
        router.submit(db, SweepRequested(), SOURCES)

        assert [item.body for item in db.scalars(select(ItemRow))] == ["fine"]
    health = services.sweep_health
    assert health.last_error is not None
    assert health.last_error.startswith("github: ")


def test_contract_errors_are_one_per_dropped_item(engine, services):
    bad = [raw("c1", originator=""), raw("", "no id"), raw("c3")]
    reader = StubReader([batch(*bad)])
    with transaction(engine) as db:
        reads, errors = read_all(db, [reader], services)

    assert [item.external_id for _, b in reads for item in b.items] == ["c3"]
    assert len(errors) == 2
    assert all(error.startswith("github: ") for error in errors)


def test_two_channels_may_share_an_external_id(engine, services):
    github = StubReader([batch(raw("1", "from github"))])
    mail = StubReader([batch(raw("1", "from mail"))], channel="mail")
    with transaction(engine) as db:
        assert sweep(db, [github, mail], services) == 2
        assert sweep(db, [github, mail], services) == 0
        assert {(i.channel, i.body) for i in db.scalars(select(ItemRow))} == {
            ("github", "from github"),
            ("mail", "from mail"),
        }


def test_stub_reader_meets_the_reader_contract(engine, services):
    reader = StubReader([batch(raw("c1"), raw("c2"))])
    with transaction(engine) as db:
        assert_meets_reader_contract(reader, db, services)


def app_services(services, router, **readers_by_app):
    """`services` with stub apps, each holding the given readers, on `router`."""
    apps = {
        name: SimpleNamespace(runtime=SimpleNamespace(readers=readers))
        for name, readers in readers_by_app.items()
    }
    return replace(services, apps=apps, router=router)


def test_installed_readers_filters_by_app(services):
    mine, theirs = StubReader([]), StubReader([], channel="mail")
    scoped = app_services(services, Router(Policy()), x=[mine], y=[theirs])
    assert installed_readers(scoped.apps) == [mine, theirs]
    assert installed_readers(scoped.apps, "x") == [mine]
    assert installed_readers(scoped.apps, "none") == []


def test_sweep_request_with_reads_is_not_read_again(engine, services):
    reader = StubReader([batch(raw("c1"))])
    router = routed(services, reader)
    request = SweepRequested(app="x").with_reads([("github", batch(raw("c1")))], [])
    with transaction(engine) as db:
        assert router.submit(db, request, SOURCES) == "allowed"
        assert db.scalars(select(ItemRow)).one().body == "hi"
    assert reader.reads == 0


def test_app_sweep_does_not_record_health(engine, services):
    router = routed(services, RaisingReader())
    request = SweepRequested(app="x").with_reads([], ["boom"])
    with transaction(engine) as db:
        router.submit(db, request, SOURCES)
    assert services.sweep_health.last_error is None
    with transaction(engine) as db:
        router.submit(db, SweepRequested(), SOURCES)
    assert services.sweep_health.last_error == "github: channel down"


def test_run_sweep_reports_items_cursor_and_errors(engine, services):
    good = StubReader([batch(raw("c1"), raw("c2"))], channel="github")
    bad = RaisingReader()
    router = routed(services, good, bad)
    scoped = app_services(services, router, x=[good, bad])
    with transaction(engine) as db:
        result = run_sweep(db, scoped, SOURCES, None)
        assert result == SweepResult(2, result.after_id, ["github: channel down"])
        (request_id,) = db.scalars(
            select(FactRow.id).where(FactRow.type == "SweepRequested")
        )
        assert result.after_id == request_id
        assert run_sweep(db, scoped, SOURCES, None).new_items == 0


def test_run_sweep_counts_only_its_own_items(engine, services):
    reader = StubReader([batch(raw("c1"))])
    scoped = app_services(services, routed(services, reader), x=[reader])
    with transaction(engine) as db:
        first = run_sweep(db, scoped, SOURCES, "x")
        reader.batches = [batch(raw("c1"), raw("c2"), raw("c3"))]
        second = run_sweep(db, scoped, SOURCES, "x")
        assert (first.new_items, second.new_items) == (1, 2)
        assert second.after_id > first.after_id


def test_run_sweep_of_an_app_leaves_other_apps_unread(engine, services):
    mine, theirs = StubReader([batch(raw("c1"))]), StubReader([], channel="mail")
    scoped = app_services(
        services, routed(services, mine, theirs), x=[mine], y=[theirs]
    )
    with transaction(engine) as db:
        run_sweep(db, scoped, SOURCES, "x")
    assert (mine.reads, theirs.reads) == (1, 0)
