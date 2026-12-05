from datetime import datetime  # noqa: TC003  (pydantic evaluates field types)
from typing import Literal

from pydantic import Field

from core.history import FactPayload
from core.route import Request
from core.triggers.spec import TriggerSpec  # noqa: TC001  (as above)

type Origin = Literal["manifest", "request"]


class TriggerCreateRequested(Request):
    """Create a Trigger of `app`; `spec` carries its name, unique within the app."""

    app: str
    spec: TriggerSpec


class TriggerUpdateRequested(Request):
    """Replace a Trigger's spec; the name stays. Only the manifest sync asks."""

    trigger_id: int
    spec: TriggerSpec


class TriggerRemoveRequested(Request):
    """Remove a Trigger made by Request; a manifest Trigger goes with its manifest."""

    trigger_id: int


class TriggerFireRequested(Request):
    """Fire an on-request Trigger now; `params` fill its `$name` templates."""

    trigger_id: int
    params: dict[str, str] = Field(default_factory=dict)


class TriggerCreated(FactPayload):
    """A Trigger was created; its id is the id of its Request Fact."""

    trigger_id: int
    app: str
    origin: Origin
    spec: TriggerSpec
    next_fire_at: datetime | None


class TriggerUpdated(FactPayload):
    """A Trigger's spec was replaced; `next_fire_at` is the slot now waiting."""

    trigger_id: int
    spec: TriggerSpec
    next_fire_at: datetime | None


class TriggerRemoved(FactPayload):
    """A Trigger was removed."""

    trigger_id: int


class TriggerFired(FactPayload):
    """A Trigger fired, and its action Request was made in the same transaction.

    A schedule firing names the slot it was `due_at` and the next one; an event or
    on-request firing names the Fact (`source_fact_id`) that fired it.
    """

    trigger_id: int
    due_at: datetime | None
    late: bool
    next_fire_at: datetime | None
    source_fact_id: int | None


class TriggerMissed(FactPayload):
    """A late schedule slot was skipped under the Trigger's `skip` rule."""

    trigger_id: int
    due_at: datetime
    next_fire_at: datetime


class TriggerFailed(FactPayload):
    """A firing's action failed and was rolled back; the Trigger moves on."""

    trigger_id: int
    error: str
    next_fire_at: datetime | None
    source_fact_id: int | None = None
