import asyncio

import pytest
from reader_support import StubReader, batch, raw
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from core import sources
from core.db import transaction
from core.history import Bus, FactRow, payload_of
from core.policy import Policy
from core.route import Router
from core.sources import SweepRequested, SweepSchedule


def sweep_requests(db):
    return list(db.scalars(select(FactRow).where(FactRow.type == "SweepRequested")))


@pytest.fixture
def due():
    return StubReader([batch(raw("c1"))])


@pytest.fixture
def router(services, due):
    router = Router(Policy())
    sources.register(router, [due], services)
    return router


def test_schedule_skips_when_no_reader_is_due(engine, router, services):
    readers = [StubReader([], is_due=False), StubReader([], is_due=False)]
    schedule = SweepSchedule(engine, Bus(), router, 10, readers, services.sweep_health)
    with transaction(engine) as db:
        assert schedule.tick(db) is False
        assert sweep_requests(db) == []


def test_schedule_sweeps_when_any_reader_is_due(engine, router, due, services):
    readers = [StubReader([], is_due=False), due]
    schedule = SweepSchedule(engine, Bus(), router, 10, readers, services.sweep_health)
    with transaction(engine) as db:
        assert schedule.tick(db) is True
        (row,) = sweep_requests(db)
        assert row.principal == "core:sources"
        assert payload_of(row) == SweepRequested()
    assert due.reads == 1


def test_schedule_run_ticks_then_sleeps(engine, router, due, services, monkeypatch):
    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 2:
            raise asyncio.CancelledError

    monkeypatch.setattr("core.sources.schedule.asyncio.sleep", fake_sleep)
    bus = Bus()
    schedule = SweepSchedule(engine, bus, router, 3, [due], services.sweep_health)

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(schedule.run())

    assert sleeps == [180, 180]
    assert bus.generation == 2
    with transaction(engine) as db:
        assert len(sweep_requests(db)) == 2


def test_schedule_run_retries_after_a_failed_tick(
    engine, router, due, services, monkeypatch
):
    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 2:
            raise asyncio.CancelledError

    monkeypatch.setattr("core.sources.schedule.asyncio.sleep", fake_sleep)
    schedule = SweepSchedule(engine, Bus(), router, 10, [due], services.sweep_health)
    ticks = []
    real_tick = schedule.tick

    def tick(db):
        ticks.append(db)
        if len(ticks) == 1:
            msg = "database is locked"
            raise OperationalError(msg, None, Exception(msg))
        return real_tick(db)

    monkeypatch.setattr(schedule, "tick", tick)

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(schedule.run())

    assert sleeps == [600, 600]
    with transaction(engine) as db:
        assert len(sweep_requests(db)) == 1
    health = services.sweep_health
    assert "database is locked" in health.last_error
    assert health.last_error_at < health.last_ok_at
