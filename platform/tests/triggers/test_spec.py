from datetime import UTC, datetime

import pytest
from pydantic import TypeAdapter, ValidationError

from core.history import FACT_TYPES
from core.registry import TaskTypeSpec
from core.triggers.spec import (
    ScheduleSpec,
    TriggerSpec,
    fact_errors,
    next_after,
    spec_errors,
)

SPEC = TypeAdapter[TriggerSpec](TriggerSpec)
CREATE = {"create_task": {"task_type": "chore", "title": "t", "description": "d"}}
STEP = {"start_step": {"kind": "work"}}
CHORE = TaskTypeSpec(
    steps=["work"],
    deliverable="x",
    verification_cost="low",
    on_failure="retry_once_then_block",
)


def schedule(**fields) -> ScheduleSpec:
    spec = SPEC.validate_python(
        {"name": "n", "kind": "schedule", "action": CREATE} | fields
    )
    assert isinstance(spec, ScheduleSpec)
    return spec


def event(**fields):
    return SPEC.validate_python(
        {"name": "n", "kind": "event", "action": CREATE} | fields
    )


def at(*args):
    return datetime(*args, tzinfo=UTC)


@pytest.mark.parametrize(
    "data",
    [
        {"kind": "schedule"},
        {"kind": "schedule", "every_minutes": 5, "daily_at": "07:00"},
        {"kind": "schedule", "every_minutes": 0},
        {"kind": "schedule", "daily_at": "7am"},
        {"kind": "schedule", "daily_at": "24:00"},
        {"kind": "schedule", "every_minutes": 5, "tz": "Mars/Base"},
        {"kind": "schedule", "every_minutes": 5, "action": STEP},
        {"kind": "schedule", "every_minutes": 5, "missed": "later"},
        {"kind": "schedule", "every_minutes": 5, "action": CREATE | STEP},
        {"kind": "schedule", "every_minutes": 5, "action": {}},
        {"kind": "schedule", "every_minutes": 5, "cron": "* * * * *"},
        {"kind": "on_request", "action": STEP},
        {"kind": "event", "action": CREATE},
        {"kind": "weekly", "action": CREATE},
    ],
)
def test_invalid_specs_are_rejected(data):
    with pytest.raises(ValidationError):
        SPEC.validate_python({"name": "n", "action": CREATE} | data)


def test_defaults_and_roundtrip():
    spec = schedule(every_minutes=5)
    assert isinstance(spec, ScheduleSpec)
    assert (spec.tz, spec.missed) == ("UTC", "run_once")
    assert SPEC.validate_python(spec.model_dump(mode="json")) == spec


def test_interval_slot_is_one_interval_after_creation():
    assert next_after(schedule(every_minutes=30), at(2026, 1, 1, 6, 10)) == at(
        2026, 1, 1, 6, 40
    )


def test_interval_slots_are_anchored_so_late_firing_does_not_drift():
    spec = schedule(every_minutes=30)
    anchor = at(2026, 1, 1, 6, 0)
    assert next_after(spec, at(2026, 1, 1, 6, 7), anchor) == at(2026, 1, 1, 6, 30)
    assert next_after(spec, at(2026, 1, 1, 8, 41), anchor) == at(2026, 1, 1, 9, 0)
    assert next_after(spec, at(2026, 1, 1, 9, 0), anchor) == at(2026, 1, 1, 9, 30)


def test_daily_slot_is_today_or_tomorrow_across_midnight():
    spec = schedule(daily_at="07:00")
    assert next_after(spec, at(2026, 1, 1, 6, 0)) == at(2026, 1, 1, 7, 0)
    assert next_after(spec, at(2026, 1, 1, 7, 0)) == at(2026, 1, 2, 7, 0)
    early = schedule(daily_at="00:30")
    assert next_after(early, at(2026, 1, 1, 23, 50)) == at(2026, 1, 2, 0, 30)


def test_daily_slot_follows_the_wall_clock_across_a_dst_change():
    spec = schedule(daily_at="09:00", tz="America/New_York")
    # New York is on EST (UTC-5) until 2025-03-09, then on EDT (UTC-4).
    assert next_after(spec, at(2025, 3, 8, 15, 0)) == at(2025, 3, 9, 13, 0)
    assert next_after(spec, at(2025, 3, 8, 13, 0)) == at(2025, 3, 8, 14, 0)


def test_spec_errors_name_what_the_app_does_not_declare():
    types = {"chore": CHORE}
    assert spec_errors(schedule(every_minutes=5), types) == []
    bad = event(
        fact="X",
        action={"create_task": CREATE["create_task"] | {"task_type": "nope"}},
    )
    assert "Task type 'nope'" in spec_errors(bad, types)[0]
    step = event(fact="X", action={"start_step": {"kind": "nope"}})
    assert "Step kind 'nope'" in spec_errors(step, types)[0]
    assert spec_errors(event(fact="X", action=STEP), types) == []


def test_fact_errors_name_unknown_facts_and_fields():
    assert fact_errors(event(fact="ItemArrived"), FACT_TYPES) == []
    assert fact_errors(event(fact="Nope"), FACT_TYPES)
    assert fact_errors(event(fact="ItemArrived", where={"nope": 1}), FACT_TYPES)
    assert fact_errors(schedule(every_minutes=5), FACT_TYPES) == []
