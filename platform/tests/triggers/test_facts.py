from datetime import UTC, datetime

from sqlalchemy import select
from triggers_support import Ticker

from core.history import FactContext, append
from core.triggers.facts import (
    TriggerCreated,
    TriggerFailed,
    TriggerFired,
    TriggerMissed,
    TriggerRemoved,
    TriggerUpdated,
)
from core.triggers.models import TriggerRow
from core.triggers.spec import ScheduleSpec

CORE = FactContext(principal="core:scheduler", app="ticker")
SPEC = ScheduleSpec.model_validate(
    {
        "name": "x",
        "kind": "schedule",
        "every_minutes": 5,
        "action": {
            "create_task": {"task_type": "chore", "title": "t", "description": "d"}
        },
    }
)
SLOT = datetime(2030, 1, 1, tzinfo=UTC)
LATER = datetime(2030, 1, 2, tzinfo=UTC)


def test_each_fact_updates_the_row(tmp_path):
    ticker = Ticker(tmp_path)
    with ticker.services.transaction() as db:
        append(
            db,
            TriggerCreated(
                trigger_id=9000,
                app="ticker",
                origin="request",
                spec=SPEC,
                next_fire_at=SLOT,
            ),
            CORE,
        )
        row = db.get_one(TriggerRow, 9000)
        assert (row.app, row.name, row.kind, row.origin) == (
            "ticker",
            "x",
            "schedule",
            "request",
        )
        assert (row.next_fire_at, row.last_fired_at, row.fact_type) == (
            SLOT,
            None,
            None,
        )
        assert row.spec == SPEC.model_dump(mode="json")

        fired = append(
            db,
            TriggerFired(
                trigger_id=9000,
                due_at=SLOT,
                late=False,
                next_fire_at=LATER,
                source_fact_id=None,
            ),
            CORE,
        )
        assert (row.last_fired_at, row.next_fire_at) == (fired.at, LATER)

        append(
            db,
            TriggerMissed(trigger_id=9000, due_at=LATER, next_fire_at=SLOT),
            CORE,
        )
        assert row.next_fire_at == SLOT
        append(
            db,
            TriggerFailed(trigger_id=9000, error="boom", next_fire_at=LATER),
            CORE,
        )
        assert row.next_fire_at == LATER
        append(
            db,
            TriggerUpdated(trigger_id=9000, spec=SPEC, next_fire_at=SLOT),
            CORE,
        )
        assert row.next_fire_at == SLOT
        append(db, TriggerRemoved(trigger_id=9000), CORE)
        assert (
            db.scalars(select(TriggerRow).where(TriggerRow.id == 9000)).first() is None
        )
    ticker.services.engine.dispose()
