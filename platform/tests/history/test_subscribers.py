import asyncio

import pytest

from core.db import transaction
from core.history import (
    Bus,
    CursorRow,
    FactContext,
    FactPayload,
    SubscriberRunner,
    append,
    facts_after,
)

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
    assert runner.stopped == {"fails": "boom"}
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

    assert runner.stopped == {"fails": "boom"}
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
