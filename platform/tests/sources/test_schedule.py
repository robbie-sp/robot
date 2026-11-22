import asyncio

import pytest
from sqlalchemy import select

from core.db import transaction
from core.history import Bus, FactRow, payload_of
from core.sources import SweepRequested, SweepSchedule


def sweep_requests(db):
    return list(db.scalars(select(FactRow).where(FactRow.type == "SweepRequested")))


def test_schedule_skips_without_open_prs(engine, router):
    schedule = SweepSchedule(engine, Bus(), router, minutes=10)
    with transaction(engine) as db:
        assert schedule.tick(db) is False
        assert sweep_requests(db) == []


def test_schedule_sweeps_with_open_pr(engine, router, pr_task):
    schedule = SweepSchedule(engine, Bus(), router, minutes=10)
    with transaction(engine) as db:
        assert schedule.tick(db) is True
        (row,) = sweep_requests(db)
        assert row.principal == "core:sources"
        assert payload_of(row) == SweepRequested()


def test_schedule_run_ticks_then_sleeps(engine, router, pr_task, monkeypatch):
    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 2:
            raise asyncio.CancelledError

    monkeypatch.setattr("core.sources.schedule.asyncio.sleep", fake_sleep)
    bus = Bus()
    schedule = SweepSchedule(engine, bus, router, minutes=3)

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(schedule.run())

    assert sleeps == [180, 180]
    assert bus.generation == 2
    with transaction(engine) as db:
        assert len(sweep_requests(db)) == 2
