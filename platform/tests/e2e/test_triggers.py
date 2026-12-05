"""Triggers of each kind through Core built on a fixture app, across a restart."""

from datetime import timedelta

from sqlalchemy import select
from triggers_support import OWNER, T0, TICKER_APPS, arrive, fact_types, titles

from core.config import Config
from core.triggers.facts import TriggerFireRequested
from core.triggers.models import TriggerRow
from core.wiring import build_core


def start(tmp_path):
    config = Config(runtime_dir=tmp_path / "runtime", apps_dir=TICKER_APPS)
    core = build_core(config)
    core.subscribers.catch_up_all()
    return core


def test_each_kind_fires_once_and_a_restart_repeats_nothing(tmp_path):
    core = start(tmp_path)
    services = core.services
    with services.transaction() as db:
        slots = db.scalars(
            select(TriggerRow.next_fire_at).where(
                TriggerRow.name.in_(["every-thirty", "skipping"])
            )
        ).all()
        assert None not in slots
        slot = max(s for s in slots if s is not None)
        # Install anchored the first slot an interval after creation.
        assert slot > T0
        arrive(db, originator="rob")
        trigger = db.scalars(
            select(TriggerRow).where(TriggerRow.name == "on-demand")
        ).one()
        services.router.submit(
            db,
            TriggerFireRequested(trigger_id=trigger.id, params={"what": "tea"}),
            OWNER,
        )
    core.subscribers.catch_up_all()
    with services.transaction() as db:
        assert core.triggers.tick(db, slot - timedelta(seconds=1)) == 0
        assert core.triggers.tick(db, slot) >= 2
    core.subscribers.catch_up_all()
    with services.transaction() as db:
        made = sorted(titles(db))
        facts = len(fact_types(db))
    assert "Demand: tea" in made
    assert "Item from rob" in made
    assert made.count("Skipping tick") == 1
    assert len(made) == 4
    assert core.subscribers.stopped == {}
    services.engine.dispose()

    again = start(tmp_path)
    with again.services.transaction() as db:
        assert again.triggers.tick(db, slot) == 0
        assert sorted(titles(db)) == made
        assert len(fact_types(db)) == facts
    again.services.engine.dispose()
