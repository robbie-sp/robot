import copy

import pytest
import yaml
from sqlalchemy import select
from triggers_support import OWNER, TICKER_APPS, Ticker, fact_types

from core.config import Config
from core.registry import Manifest
from core.triggers.facts import TriggerCreateRequested
from core.triggers.handlers import TriggerInvalid
from core.triggers.models import TriggerRow
from core.triggers.sync import sync
from core.wiring import build_services

NAMES = ["daily-review", "every-thirty", "skipping", "github-item", "on-demand"]
CREATE = {"create_task": {"task_type": "chore", "title": "t", "description": "d"}}


def manifest_data():
    return yaml.safe_load((TICKER_APPS / "ticker/manifest.yaml").read_text())


def names(db):
    return list(db.scalars(select(TriggerRow.name).order_by(TriggerRow.id)))


def resync(ticker, data):
    with ticker.services.transaction() as db:
        sync(db, ticker.router, Manifest.model_validate(data))


def test_install_makes_the_manifest_triggers_rows(tmp_path):
    ticker = Ticker(tmp_path)
    with ticker.services.transaction() as db:
        assert names(db) == NAMES
        rows = {row.name: row for row in db.scalars(select(TriggerRow))}
        assert {row.origin for row in rows.values()} == {"manifest"}
        assert rows["github-item"].fact_type == "ItemArrived"
        assert rows["github-item"].next_fire_at is None
        assert rows["every-thirty"].next_fire_at is not None
        assert rows["daily-review"].kind == "schedule"
        assert fact_types(db, "TriggerCreated") == ["TriggerCreated"] * 5
        created = db.scalars(select(TriggerRow.id)).all()
        assert all(trigger_id > 0 for trigger_id in created)
    ticker.services.engine.dispose()


def test_a_second_sync_makes_no_facts(tmp_path):
    ticker = Ticker(tmp_path)
    with ticker.services.transaction() as db:
        before = len(fact_types(db))
        slots = {row.name: row.next_fire_at for row in db.scalars(select(TriggerRow))}
    resync(ticker, manifest_data())
    with ticker.services.transaction() as db:
        assert len(fact_types(db)) == before
        assert slots == {
            row.name: row.next_fire_at for row in db.scalars(select(TriggerRow))
        }
    ticker.services.engine.dispose()


def test_restart_keeps_rows_and_slots_and_makes_no_facts(tmp_path):
    ticker = Ticker(tmp_path)
    with ticker.services.transaction() as db:
        before = len(fact_types(db))
        slot = ticker.trigger(db, "every-thirty").next_fire_at
    ticker.services.engine.dispose()
    again = build_services(ticker.config)
    with again.transaction() as db:
        assert len(fact_types(db)) == before
        assert ticker.trigger(db, "every-thirty").next_fire_at == slot
    again.engine.dispose()


def test_a_changed_trigger_is_updated_keeping_its_slot_unless_the_schedule_moved(
    tmp_path,
):
    ticker = Ticker(tmp_path)
    data = manifest_data()
    triggers = {t["name"]: t for t in data["triggers"]}
    triggers["every-thirty"]["action"]["create_task"]["title"] = "New $date"
    triggers["skipping"]["every_minutes"] = 45
    with ticker.services.transaction() as db:
        slots = {row.name: row.next_fire_at for row in db.scalars(select(TriggerRow))}
        fired = ticker.trigger(db, "every-thirty")
        fired.last_fired_at = slots["every-thirty"]
        db.flush()
    resync(ticker, data)
    with ticker.services.transaction() as db:
        assert fact_types(db, "TriggerUpdated") == ["TriggerUpdated"] * 2
        thirty = ticker.trigger(db, "every-thirty")
        assert thirty.spec["action"]["create_task"]["title"] == "New $date"
        assert thirty.next_fire_at == slots["every-thirty"]
        assert thirty.last_fired_at is not None
        skipping = ticker.trigger(db, "skipping")
        assert skipping.spec["every_minutes"] == 45
        assert skipping.next_fire_at != slots["skipping"]
    ticker.services.engine.dispose()


def test_a_dropped_trigger_goes_but_request_triggers_stay(tmp_path):
    ticker = Ticker(tmp_path)
    with ticker.services.transaction() as db:
        ticker.router.submit(
            db,
            TriggerCreateRequested.model_validate(
                {
                    "app": "ticker",
                    "spec": {"name": "mine", "kind": "on_request", "action": CREATE},
                }
            ),
            OWNER,
        )
    data = copy.deepcopy(manifest_data())
    data["triggers"] = [t for t in data["triggers"] if t["name"] != "skipping"]
    resync(ticker, data)
    with ticker.services.transaction() as db:
        assert "skipping" not in names(db)
        assert "mine" in names(db)
        assert fact_types(db, "TriggerRemoved") == ["TriggerRemoved"]
    data["triggers"] = []
    resync(ticker, data)
    with ticker.services.transaction() as db:
        assert names(db) == ["mine"]
    ticker.services.engine.dispose()


def test_a_manifest_trigger_on_an_unknown_fact_stops_core_starting(tmp_path):
    data = manifest_data()
    data["triggers"].append(
        {"name": "bad", "kind": "event", "fact": "NoSuchFact", "action": CREATE}
    )
    apps = tmp_path / "apps" / "ticker"
    apps.mkdir(parents=True)
    (apps / "manifest.yaml").write_text(yaml.safe_dump(data))
    config = Config(runtime_dir=tmp_path / "runtime", apps_dir=tmp_path / "apps")
    with pytest.raises(TriggerInvalid, match="not a Fact type"):
        build_services(config)
