from datetime import timedelta

import pytest
from sqlalchemy import select
from triggers_support import (
    MANAGER,
    OWNER,
    T0,
    Ticker,
    arrive,
    fact_types,
    titles,
)

from core.history import FactRow, SubscriberRunner
from core.registry import AppRow
from core.triggers.facts import TriggerCreateRequested
from core.work import StepRow, TaskRow
from core.work.tasks.facts import TaskCreateRequested

SLOT = T0 + timedelta(minutes=30)
CREATE = {"create_task": {"task_type": "chore", "title": "t", "description": "d"}}


@pytest.fixture
def ticker(tmp_path):
    ticker = Ticker(tmp_path)
    with ticker.services.transaction() as db:
        for name in ("daily-review", "every-thirty", "skipping"):
            ticker.move(db, name, SLOT)
        ticker.move(db, "daily-review", SLOT + timedelta(days=1))
    yield ticker
    ticker.services.engine.dispose()


def make_trigger(ticker, db, **spec):
    ticker.router.submit(
        db,
        TriggerCreateRequested.model_validate(
            {"app": "ticker", "spec": {"action": CREATE} | spec}
        ),
        OWNER,
    )


def test_on_time_fires_once_and_moves_the_slot(ticker):
    with ticker.services.transaction() as db:
        assert ticker.scheduler.tick(db, T0) == 0
        assert titles(db) == []
        assert ticker.scheduler.tick(db, SLOT) == 2
        assert sorted(titles(db)) == ["Skipping tick", "Tick of 2026-12-01"]
        every = ticker.trigger(db, "every-thirty")
        assert every.next_fire_at == SLOT + timedelta(minutes=30)
        assert every.last_fired_at is not None
        fired = db.scalars(select(FactRow).where(FactRow.type == "TriggerFired")).all()
        assert {f.principal for f in fired} == {"core:scheduler"}
        assert all(f.payload["late"] is False for f in fired)
        assert ticker.scheduler.tick(db, SLOT) == 0
        assert len(titles(db)) == 2


def test_the_task_is_made_by_the_scheduler_on_the_ordinary_route(ticker):
    with ticker.services.transaction() as db:
        ticker.scheduler.tick(db, SLOT)
        request = db.scalars(
            select(FactRow).where(FactRow.type == "TaskCreateRequested")
        ).first()
        assert (request.principal, request.app) == ("core:scheduler", "ticker")
        assert "RequestAllowed" in fact_types(db)
        task = db.scalars(select(TaskRow)).first()
        assert (task.app, task.project_id, task.task_type) == ("ticker", None, "chore")


def test_late_run_once_fires_once_for_several_missed_slots(ticker):
    now = SLOT + timedelta(hours=5, minutes=7)
    with ticker.services.transaction() as db:
        ticker.scheduler.tick(db, now)
        assert titles(db).count("Tick of 2026-12-01") == 1
        every = ticker.trigger(db, "every-thirty")
        assert every.next_fire_at == T0 + timedelta(hours=6)  # anchored
        fired = db.scalars(select(FactRow).where(FactRow.type == "TriggerFired")).all()
        assert all(f.payload["late"] is True for f in fired)
        assert ticker.scheduler.tick(db, now) == 0


def test_late_skip_records_a_miss_and_fires_nothing(ticker):
    now = SLOT + timedelta(hours=1, minutes=10)
    with ticker.services.transaction() as db:
        ticker.scheduler.tick(db, now)
        assert "Skipping tick" not in titles(db)
        skipping = ticker.trigger(db, "skipping")
        assert skipping.next_fire_at == T0 + timedelta(hours=2)
        assert skipping.last_fired_at is None
        (missed,) = db.scalars(
            select(FactRow).where(FactRow.type == "TriggerMissed")
        ).all()
        assert missed.payload["due_at"].startswith("2026-12-01T06:30")


def test_within_the_grace_a_skip_trigger_still_fires(ticker):
    with ticker.services.transaction() as db:
        ticker.scheduler.tick(db, SLOT + timedelta(seconds=90))
        assert "Skipping tick" in titles(db)
        assert "TriggerMissed" not in fact_types(db)


def test_a_denied_action_leaves_a_failure_and_an_unchanged_world(ticker):
    with ticker.services.transaction() as db:
        make_trigger(
            ticker,
            db,
            name="strict",
            kind="schedule",
            every_minutes=5,
            action={
                "create_task": {
                    "task_type": "chore",
                    "title": "Needs $missing",
                    "description": "d",
                }
            },
        )
        strict = ticker.trigger(db, "strict")
        ticker.move(db, "strict", T0)
        for name in ("daily-review", "every-thirty", "skipping"):
            ticker.move(db, name, T0 + timedelta(days=9))
        before = len(fact_types(db, "TaskCreateRequested", "TriggerFired"))
        assert ticker.scheduler.tick(db, T0) == 0
        assert len(fact_types(db, "TaskCreateRequested", "TriggerFired")) == before
        (failed,) = db.scalars(
            select(FactRow).where(FactRow.type == "TriggerFailed")
        ).all()
        assert "missing" in failed.payload["error"]
        assert titles(db) == []
        assert strict.next_fire_at == T0 + timedelta(minutes=5)
        assert strict.last_fired_at is None


def test_a_failure_in_one_trigger_does_not_stop_the_others(ticker):
    with ticker.services.transaction() as db:
        make_trigger(
            ticker,
            db,
            name="broken",
            kind="schedule",
            every_minutes=5,
            action={
                "create_task": {"task_type": "chore", "title": "$x", "description": "d"}
            },
        )
        ticker.move(db, "broken", SLOT)
        assert ticker.scheduler.tick(db, SLOT) == 2
        assert "TriggerFailed" in fact_types(db)
        assert len(titles(db)) == 2


def test_a_paused_app_does_not_fire_and_fires_late_on_resume(ticker):
    with ticker.services.transaction() as db:
        db.get_one(AppRow, "ticker").lifecycle = "paused"
        assert ticker.scheduler.tick(db, SLOT + timedelta(hours=3)) == 0
        assert titles(db) == []
        arrive(db)
        db.get_one(AppRow, "ticker").lifecycle = "live"
        every = ticker.trigger(db, "every-thirty")
        assert every.next_fire_at == SLOT
        ticker.scheduler.tick(db, SLOT + timedelta(hours=3))
        assert titles(db).count("Tick of 2026-12-01") == 1
        assert "Skipping tick" not in titles(db)
        assert "TriggerMissed" in fact_types(db)


def test_a_paused_app_does_not_fire_event_triggers(ticker):
    with ticker.services.transaction() as db:
        db.get_one(AppRow, "ticker").lifecycle = "paused"
        ticker.scheduler.handle(db, arrive(db))
        assert titles(db) == []
        assert "TriggerFailed" not in fact_types(db)


def test_an_item_on_a_trusted_channel_creates_a_task(ticker):
    with ticker.services.transaction() as db:
        item = arrive(db, originator="rob")
        ticker.scheduler.handle(db, item)
        assert titles(db) == ["Item from rob"]
        (task,) = db.scalars(select(TaskRow)).all()
        assert task.description == "Please look"
        (fired,) = db.scalars(
            select(FactRow).where(FactRow.type == "TriggerFired")
        ).all()
        assert fired.payload["source_fact_id"] == item.id
        assert fired.payload["due_at"] is None


def test_an_event_that_does_not_match_where_fires_nothing(ticker):
    with ticker.services.transaction() as db:
        for fact in (arrive(db, trust="unknown"), arrive(db, channel="mail")):
            ticker.scheduler.handle(db, fact)
        assert titles(db) == []
        assert "TriggerFired" not in fact_types(db)


def test_a_trigger_on_task_created_ignores_the_schedulers_own_task(ticker):
    with ticker.services.transaction() as db:
        make_trigger(
            ticker, db, name="echo", kind="event", fact="TaskCreated", action=CREATE
        )
        ticker.scheduler.tick(db, SLOT)
        for fact in db.scalars(select(FactRow).order_by(FactRow.id)).all():
            ticker.scheduler.handle(db, fact)
        assert len(titles(db)) == 2  # the two ticks' Tasks, and nothing from "echo"


def test_a_trigger_on_task_created_fires_on_another_principals_task(ticker):
    with ticker.services.transaction() as db:
        make_trigger(
            ticker, db, name="echo", kind="event", fact="TaskCreated", action=CREATE
        )
        ticker.router.submit(
            db,
            TaskCreateRequested(
                project_id=None, task_type="chore", title="Mine", description="d"
            ),
            MANAGER,
        )
        created = db.scalars(select(FactRow).where(FactRow.type == "TaskCreated")).one()
        ticker.scheduler.handle(db, created)
        assert titles(db) == ["Mine", "t"]


def test_a_backlog_of_events_fires_each_once_after_catch_up(ticker):
    with ticker.services.transaction() as db:
        for _ in range(3):
            arrive(db, originator="rob")
    runner = SubscriberRunner(
        ticker.services.engine, ticker.services.bus, [ticker.scheduler]
    )
    runner.catch_up(ticker.scheduler)
    assert runner.catch_up(ticker.scheduler) == 0
    with ticker.services.transaction() as db:
        assert titles(db) == ["Item from rob"] * 3
        assert len(fact_types(db, "TriggerFired")) == 3


def test_a_denied_event_action_does_not_stop_the_subscriber(ticker):
    with ticker.services.transaction() as db:
        make_trigger(
            ticker,
            db,
            name="step",
            kind="event",
            fact="ItemArrived",
            where={"channel": "chat"},
            action={"start_step": {"kind": "work"}},
        )
        arrive(db, channel="chat")
        arrive(db, originator="rob")
    runner = SubscriberRunner(
        ticker.services.engine, ticker.services.bus, [ticker.scheduler]
    )
    runner.catch_up(ticker.scheduler)
    assert runner.stopped == {}
    with ticker.services.transaction() as db:
        (failed,) = db.scalars(
            select(FactRow).where(FactRow.type == "TriggerFailed")
        ).all()
        assert "names a Task" in failed.payload["error"]
        assert titles(db) == ["Item from rob"]


def test_start_step_starts_a_step_on_the_task_of_the_fact(ticker):
    with ticker.services.transaction() as db:
        make_trigger(
            ticker,
            db,
            name="step",
            kind="event",
            fact="ItemArrived",
            where={"channel": "chat"},
            action={"start_step": {"kind": "work", "input": {"why": "item"}}},
        )
        ticker.router.submit(
            db,
            TaskCreateRequested(
                project_id=None, task_type="chore", title="Mine", description="d"
            ),
            MANAGER,
        )
        task_id = db.scalars(select(TaskRow.id)).one()
        ticker.scheduler.handle(db, arrive(db, channel="chat", task_id=task_id))
        step = db.scalars(select(StepRow)).one()
        assert (step.kind, step.task_id, step.input) == (
            "work",
            task_id,
            {"why": "item"},
        )
        request = db.scalars(
            select(FactRow).where(FactRow.type == "StepStartRequested")
        ).one()
        assert request.principal == "core:scheduler"
