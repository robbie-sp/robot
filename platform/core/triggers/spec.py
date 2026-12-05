"""What a Trigger is: its validated spec, and when a schedule is next due.

Pure: this module reads no database and holds the only knowledge of the schedule
forms, so another form (cron) is added in `next_after` and `ScheduleSpec`.
"""

import re
from datetime import UTC, datetime, time, timedelta
from typing import TYPE_CHECKING, Annotated, Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

if TYPE_CHECKING:
    from collections.abc import Mapping

    from core.registry.manifest import TaskTypeSpec

DAILY_AT = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


class CreateTaskAction(BaseModel):
    """Create a Task of `task_type`; `title` and `description` are `$name` templates."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    task_type: str
    title: str
    description: str


class StartStepAction(BaseModel):
    """Start a Step of `kind` on the Task of the Fact that fired the Trigger."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: str
    input: dict[str, JsonValue] = {}


class Action(BaseModel):
    """What a firing does: exactly one of creating a Task and starting a Step."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    create_task: CreateTaskAction | None = None
    start_step: StartStepAction | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> Self:
        if (self.create_task is None) == (self.start_step is None):
            msg = "an action is exactly one of create_task and start_step"
            raise ValueError(msg)
        return self


class _TriggerBase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: Annotated[str, Field(min_length=1)]
    action: Action


class ScheduleSpec(_TriggerBase):
    """Fires every `every_minutes`, or daily at `daily_at` ("HH:MM") in `tz`."""

    kind: Literal["schedule"]
    every_minutes: Annotated[int, Field(gt=0)] | None = None
    daily_at: str | None = None
    tz: str = "UTC"
    missed: Literal["run_once", "skip"] = "run_once"

    @model_validator(mode="after")
    def _check(self) -> Self:
        if (self.every_minutes is None) == (self.daily_at is None):
            msg = "a schedule has exactly one of every_minutes and daily_at"
            raise ValueError(msg)
        if self.daily_at is not None and not DAILY_AT.match(self.daily_at):
            msg = f"daily_at must be HH:MM, got {self.daily_at!r}"
            raise ValueError(msg)
        try:
            ZoneInfo(self.tz)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            msg = f"unknown tz {self.tz!r}"
            raise ValueError(msg) from exc
        if self.action.start_step is not None:
            msg = "start_step needs the Task of a Fact: only an event Trigger has one"
            raise ValueError(msg)
        return self


class EventSpec(_TriggerBase):
    """Fires on each Fact of type `fact` whose payload fields equal `where`."""

    kind: Literal["event"]
    fact: str
    where: dict[str, JsonValue] = {}


class OnRequestSpec(_TriggerBase):
    """Fires when a `TriggerFireRequested` names it."""

    kind: Literal["on_request"]

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.action.start_step is not None:
            msg = "start_step needs the Task of a Fact: only an event Trigger has one"
            raise ValueError(msg)
        return self


type TriggerSpec = Annotated[
    ScheduleSpec | EventSpec | OnRequestSpec, Field(discriminator="kind")
]


def next_after(
    spec: ScheduleSpec, instant: datetime, anchor: datetime | None = None
) -> datetime:
    """Return the first slot of `spec` after `instant`, in UTC.

    An interval's slots are `anchor + k * interval` (the anchor is `instant` if
    none is given), so a late firing does not move the schedule. A daily slot is
    the next `daily_at` on the wall clock of `spec.tz`.
    """
    if spec.every_minutes is not None:
        step = timedelta(minutes=spec.every_minutes)
        base = anchor if anchor is not None else instant
        return base + ((instant - base) // step + 1) * step
    # `ScheduleSpec` has an interval or a daily time, and a daily time is HH:MM.
    hour, minute = divmod(_minutes_of_day(spec.daily_at or ""), 60)
    zone = ZoneInfo(spec.tz)
    day = instant.astimezone(zone).date()
    while True:
        slot = datetime.combine(day, time(hour, minute), tzinfo=zone).astimezone(UTC)
        if slot > instant:
            return slot
        day += timedelta(days=1)


def _minutes_of_day(daily_at: str) -> int:
    hour, minute = daily_at.split(":")
    return int(hour) * 60 + int(minute)


def spec_errors(
    spec: ScheduleSpec | EventSpec | OnRequestSpec,
    task_types: Mapping[str, TaskTypeSpec],
) -> list[str]:
    """Name what in `spec`'s action the app's Task types do not declare."""
    errors = []
    create = spec.action.create_task
    if create is not None and create.task_type not in task_types:
        errors.append(
            f"trigger {spec.name}: Task type {create.task_type!r} "
            f"is not one of {list(task_types)}"
        )
    start = spec.action.start_step
    if start is not None:
        kinds = {kind for t in task_types.values() for kind in t.steps}
        if start.kind not in kinds:
            errors.append(
                f"trigger {spec.name}: Step kind {start.kind!r} "
                f"is not a Step of any Task type: {sorted(kinds)}"
            )
    return errors


def fact_errors(
    spec: ScheduleSpec | EventSpec | OnRequestSpec,
    fact_types: Mapping[str, type[BaseModel]],
) -> list[str]:
    """Name what in an event `spec` is not a registered Fact type or its field."""
    if not isinstance(spec, EventSpec):
        return []
    fact_type = fact_types.get(spec.fact)
    if fact_type is None:
        return [f"trigger {spec.name}: {spec.fact!r} is not a Fact type"]
    unknown = sorted(set(spec.where) - set(fact_type.model_fields))
    if unknown:
        return [f"trigger {spec.name}: {spec.fact} has no fields {unknown}"]
    return []
