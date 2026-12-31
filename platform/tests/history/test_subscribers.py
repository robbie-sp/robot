import asyncio
from contextlib import suppress

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import OperationalError

from core.db import transaction
from core.history import (
    Bus,
    CursorRow,
    FactContext,
    FactPayload,
    FactRow,
    Stopped,
    SubscriberRunner,
    append,
    facts_after,
    payload_of,
)
from core.history.skip import (
    SubscriberNotStoppedAt,
    SubscriberSkipped,
    SubscriberSkipRequested,
)
from core.history.skip import register as register_skip
from core.policy import Policy
from core.route import Router

OWNER = FactContext(principal="owner")


class SubThing(FactPayload):
    n: int


class SubEcho(FactPayload):
    n: int


class Echoer:
    name = "echoer"

    def handle(self, db, fact):
        if fact.type == "SubThing":
            append(db, SubEcho(n=fact.payload["n"]), OWNER)


class FailsOnSecond:
    name = "fails"

    def __init__(self):
        self.calls = 0

    def handle(self, db, fact):
        self.calls += 1
        append(db, SubEcho(n=fact.id), OWNER)
        if self.calls == 2:
            msg = "boom"
            raise RuntimeError(msg)


def add_things(engine, count):
    with transaction(engine) as db:
        return [append(db, SubThing(n=i), OWNER).id for i in range(count)]


def cursor_of(engine, name):
    with transaction(engine) as db:
        cursor = db.get(CursorRow, name)
        return None if cursor is None else cursor.fact_id


class ReadsTwice:
    """Counts the log, has another writer try to append once, then counts again."""

    name = "reads-twice"

    def __init__(self, other_writer):
        self.other_writer = other_writer
        self.counts = []

    def handle(self, db, fact):
        first = len(facts_after(db, 0))
        if not self.counts:
            # The other writer does not wait for the lock: it lands now or never.
            with suppress(OperationalError):
                add_things(self.other_writer, 1)
        self.counts.append((first, len(facts_after(db, 0))))


def test_a_reaction_sees_one_state_of_the_log(engine):
    add_things(engine, 1)
    other_writer = create_engine(engine.url, connect_args={"timeout": 0})
    sub = ReadsTwice(other_writer)
    SubscriberRunner(engine, Bus(), [sub]).catch_up(sub)
    other_writer.dispose()
    assert sub.counts == [(1, 1)]


def test_subscriber_cursor_advances_with_its_writes(engine):
    ids = add_things(engine, 2)
    runner = SubscriberRunner(engine, Bus(), [Echoer()])
    assert runner.catch_up(Echoer()) == 4  # two Things, then their two Echoes
    with transaction(engine) as db:
        facts = facts_after(db, 0)
    assert [f.type for f in facts] == ["SubThing"] * 2 + ["SubEcho"] * 2
    assert cursor_of(engine, "echoer") == facts[-1].id
    assert ids == [facts[0].id, facts[1].id]
    assert runner.catch_up(Echoer()) == 0
    assert len(facts) == 4


def test_subscriber_error_stops_at_fact(engine):
    ids = add_things(engine, 3)
    runner = SubscriberRunner(engine, Bus(), [])
    with pytest.raises(RuntimeError, match="boom"):
        runner.catch_up(FailsOnSecond())
    assert cursor_of(engine, "fails") == ids[0]
    with transaction(engine) as db:
        types = [f.type for f in facts_after(db, 0)]
    assert (
        types.count("SubEcho") == 1
    )  # first Fact's write committed, second rolled back


def test_catch_up_wakes_bus_after_commit(engine):
    add_things(engine, 1)
    bus = Bus()
    SubscriberRunner(engine, bus, []).catch_up(Echoer())
    assert bus.generation > 0


async def test_run_catches_up_after_wake_and_records_failure(engine):
    bus = Bus()
    echoer = Echoer()
    failing = FailsOnSecond()
    runner = SubscriberRunner(engine, bus, [echoer, failing])
    task = asyncio.create_task(runner.run())
    try:
        await asyncio.to_thread(add_things, engine, 2)
        bus.wake()
        async with asyncio.timeout(5):
            while "fails" not in runner.stopped or cursor_of(engine, "echoer") != 5:  # noqa: ASYNC110
                await asyncio.sleep(0.01)
    finally:
        task.cancel()
    assert runner.stopped == {"fails": Stopped(error="boom", fact_id=2)}
    with transaction(engine) as db:
        echoes = [f for f in facts_after(db, 0) if f.type == "SubEcho"]
    assert len(echoes) == 3  # 2 from echoer + 1 committed by failing


def test_catch_up_on_empty_log_does_not_wake_bus(engine):
    bus = Bus()
    assert SubscriberRunner(engine, bus, []).catch_up(Echoer()) == 0
    assert bus.generation == 0


async def test_run_is_idle_when_there_are_no_facts(engine):
    bus = Bus()
    runner = SubscriberRunner(engine, bus, [Echoer(), FailsOnSecond()])
    task = asyncio.create_task(runner.run())
    try:
        await asyncio.sleep(0.3)
    finally:
        task.cancel()
    assert bus.generation == 0


def test_catch_up_all_records_a_failure_and_goes_on(engine):
    """A subscriber that fails catching up stops; the ones after it catch up."""
    add_things(engine, 1)
    runner = SubscriberRunner(engine, Bus(), [FailsOnSecond(), Echoer()])

    runner.catch_up_all()

    assert runner.stopped == {"fails": Stopped(error="boom", fact_id=2)}
    assert cursor_of(engine, "echoer") is not None
    assert runner.catch_up(Echoer()) == 0


async def test_run_skips_a_subscriber_stopped_at_catch_up(engine):
    add_things(engine, 1)
    failing = FailsOnSecond()
    runner = SubscriberRunner(engine, Bus(), [failing, Echoer()])
    runner.catch_up_all()
    calls = failing.calls
    task = asyncio.create_task(runner.run())
    try:
        await asyncio.to_thread(add_things, engine, 1)
        runner._bus.wake()
        async with asyncio.timeout(5):
            while cursor_of(engine, "echoer") != 5:  # noqa: ASYNC110
                await asyncio.sleep(0.01)
    finally:
        task.cancel()
    assert failing.calls == calls


def caught_up(engine, runner):
    with transaction(engine) as db:
        return runner.caught_up(db)


def test_caught_up_only_once_every_subscriber_handled_the_newest_fact(engine):
    echoer, poisoned = Echoer(), Poisoned(poison_id=None)
    runner = SubscriberRunner(engine, Bus(), [echoer, poisoned])
    assert caught_up(engine, runner)

    add_things(engine, 1)
    assert not caught_up(engine, runner)
    runner.catch_up(echoer)
    assert not caught_up(engine, runner)
    runner.catch_up(poisoned)
    assert caught_up(engine, runner)


def test_a_stopped_subscriber_does_not_count_as_behind(engine):
    (poison,) = add_things(engine, 1)
    runner = SubscriberRunner(engine, Bus(), [Poisoned(poison)])
    assert not caught_up(engine, runner)
    runner.catch_up_all()
    assert "poisoned" in runner.stopped
    assert caught_up(engine, runner)


def test_a_subscriber_that_stops_wakes_the_bus(engine):
    """Whoever waits for the subscribers to catch up need no longer wait for it."""
    (poison,) = add_things(engine, 1)
    bus = Bus()
    SubscriberRunner(engine, bus, [Poisoned(poison)]).catch_up_all()
    assert bus.generation > 0


class Poisoned:
    """Raises on one Fact, the poisoned one; records every other Fact it handles."""

    name = "poisoned"

    def __init__(self, poison_id):
        self.poison_id = poison_id
        self.seen = []

    def handle(self, db, fact):
        if fact.id == self.poison_id:
            msg = "poison"
            raise RuntimeError(msg)
        self.seen.append(fact.id)


def skip_router(runner):
    router = Router(Policy())
    register_skip(router, runner)
    return router


def submit_skip(engine, bus, router, subscriber, fact_id):
    with transaction(engine, bus) as db:
        router.submit(
            db, SubscriberSkipRequested(subscriber=subscriber, fact_id=fact_id), OWNER
        )


def skipped_payloads(engine):
    with transaction(engine) as db:
        rows = db.scalars(select(FactRow).where(FactRow.type == "SubscriberSkipped"))
        return [payload_of(row) for row in rows]


def test_on_stop_is_called_when_a_subscriber_stops(engine):
    add_things(engine, 1)
    stops = []
    runner = SubscriberRunner(
        engine, Bus(), [FailsOnSecond()], on_stop=lambda: stops.append(True)
    )

    runner.catch_up_all()

    assert stops == [True]


async def test_skip_resumes_after_the_poisoned_fact(engine):
    poison, after = add_things(engine, 2)
    bus = Bus()
    poisoned = Poisoned(poison)
    runner = SubscriberRunner(engine, bus, [poisoned])
    router = skip_router(runner)
    task = asyncio.create_task(runner.run())
    try:
        async with asyncio.timeout(5):
            while "poisoned" not in runner.stopped:  # noqa: ASYNC110
                await asyncio.sleep(0.01)
        assert runner.stopped == {"poisoned": Stopped(error="poison", fact_id=poison)}

        await asyncio.to_thread(submit_skip, engine, bus, router, "poisoned", poison)

        async with asyncio.timeout(5):
            while after not in poisoned.seen:  # noqa: ASYNC110
                await asyncio.sleep(0.01)
    finally:
        task.cancel()
    assert runner.stopped == {}
    assert poison not in poisoned.seen
    assert skipped_payloads(engine) == [
        SubscriberSkipped(subscriber="poisoned", fact_id=poison, error="poison")
    ]


def test_skip_wrong_fact_rejected(engine):
    poison, after = add_things(engine, 2)
    runner = SubscriberRunner(engine, Bus(), [Poisoned(poison), Echoer()])
    router = skip_router(runner)
    runner.catch_up_all()

    with pytest.raises(SubscriberNotStoppedAt, match="stopped at"):
        submit_skip(engine, Bus(), router, "poisoned", after)
    with pytest.raises(ValueError, match="echoer is not stopped"):
        submit_skip(engine, Bus(), router, "echoer", poison)

    assert runner.stopped == {"poisoned": Stopped(error="poison", fact_id=poison)}
    assert cursor_of(engine, "poisoned") is None
    assert skipped_payloads(engine) == []
