import asyncio

import pytest
from github_support import FailingPrTool
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from core import sources
from core.db import transaction
from core.history import Bus, FactRow, payload_of
from core.policy import Policy
from core.route import Router
from core.sources import ItemRow, SweepRequested, SweepSchedule

REPO = "robbie-sp/robot"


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


def test_schedule_run_survives_a_failing_pr(
    engine, two_pr_tasks, tool, fake_github, monkeypatch
):
    """A PR GitHub fails to read is skipped; the other PRs' items arrive."""
    (_, failing), (ok_task, ok) = two_pr_tasks
    fake_github.add_comment(REPO, failing, "alice", "later")
    fake_github.add_comment(REPO, ok, "alice", "now")
    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)
        raise asyncio.CancelledError

    monkeypatch.setattr("core.sources.schedule.asyncio.sleep", fake_sleep)
    router = Router(Policy())
    sources.register(router, FailingPrTool(tool, {failing}))
    schedule = SweepSchedule(engine, Bus(), router, minutes=10)

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(schedule.run())

    with transaction(engine) as db:
        (item,) = db.scalars(select(ItemRow))
        assert (item.task_id, item.body) == (ok_task, "now")


def test_schedule_run_retries_after_a_failed_tick(engine, router, pr_task, monkeypatch):
    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 2:
            raise asyncio.CancelledError

    monkeypatch.setattr("core.sources.schedule.asyncio.sleep", fake_sleep)
    schedule = SweepSchedule(engine, Bus(), router, minutes=10)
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
