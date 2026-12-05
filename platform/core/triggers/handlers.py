from datetime import datetime  # noqa: TC003
from typing import TYPE_CHECKING

from sqlalchemy import select

from core.history import FACT_TYPES, FactRow, append, ctx_of
from core.registry import AppRow
from core.route import Request
from core.triggers.facts import (
    TriggerCreated,
    TriggerCreateRequested,
    TriggerFireRequested,
    TriggerRemoved,
    TriggerRemoveRequested,
    TriggerUpdated,
    TriggerUpdateRequested,
)
from core.triggers.fire import fire, spec_of
from core.triggers.models import TriggerRow
from core.triggers.spec import (
    ScheduleSpec,
    TriggerSpec,
    fact_errors,
    next_after,
    spec_errors,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.orm import Session

    from core.registry import InstalledApp
    from core.route import Handler, Router, Validator

TRIGGERS_PRINCIPAL = "core:triggers"
REGISTRY_PRINCIPAL = "core:registry"


class TriggerInvalid(ValueError):  # noqa: N818
    """The Request names a Trigger or a spec that cannot be."""


class TriggerDeniedError(PermissionError):
    """A Manager asked about a Trigger of another app."""


def _expect[R: Request](request: Request, request_type: type[R]) -> R:
    if not isinstance(request, request_type):
        msg = f"expected {request_type.__name__}, got {type(request).__name__}"
        raise TypeError(msg)
    return request


def _spec_errors(
    apps: Mapping[str, InstalledApp], app: str, spec: TriggerSpec
) -> list[str]:
    return [
        *spec_errors(spec, apps[app].manifest.task_types),
        *fact_errors(spec, FACT_TYPES),
    ]


def _trigger(db: Session, trigger_id: int) -> TriggerRow:
    trigger = db.get(TriggerRow, trigger_id)
    if trigger is None:
        msg = f"no Trigger {trigger_id}"
        raise TriggerInvalid(msg)
    return trigger


def _authorise(principal: str, app: str) -> None:
    """Let the owner and Core act on any app's Trigger, a Manager on its own."""
    if principal.startswith("manager:") and principal != f"manager:{app}":
        msg = f"{principal} may not change a Trigger of {app}"
        raise TriggerDeniedError(msg)


def _first_slot(spec: TriggerSpec, after: datetime) -> datetime | None:
    return next_after(spec, after) if isinstance(spec, ScheduleSpec) else None


def _schedule_key(spec: TriggerSpec) -> tuple[int | None, str | None, str] | None:
    """Return what decides a schedule's slots, or None for a Trigger without one."""
    if not isinstance(spec, ScheduleSpec):
        return None
    return (spec.every_minutes, spec.daily_at, spec.tz)


def make_create_check(apps: Mapping[str, InstalledApp]) -> Validator:
    """Reject a Trigger for an app not installed, with a bad spec or a taken name."""

    def check(db: Session, request: Request) -> Request:
        create = _expect(request, TriggerCreateRequested)
        if create.app not in apps:
            msg = f"no app {create.app!r}"
            raise TriggerInvalid(msg)
        errors = _spec_errors(apps, create.app, create.spec)
        if errors:
            raise TriggerInvalid("; ".join(errors))
        taken = db.scalar(
            select(TriggerRow.id).where(
                TriggerRow.app == create.app, TriggerRow.name == create.spec.name
            )
        )
        if taken is not None:
            msg = f"{create.app} already has a Trigger named {create.spec.name!r}"
            raise TriggerInvalid(msg)
        return create

    return check


def make_update_check(apps: Mapping[str, InstalledApp]) -> Validator:
    """Reject a new spec that is invalid or renames the Trigger."""

    def check(db: Session, request: Request) -> Request:
        update = _expect(request, TriggerUpdateRequested)
        trigger = _trigger(db, update.trigger_id)
        if update.spec.name != trigger.name:
            msg = f"a Trigger keeps its name {trigger.name!r}"
            raise TriggerInvalid(msg)
        errors = _spec_errors(apps, trigger.app, update.spec)
        if errors:
            raise TriggerInvalid("; ".join(errors))
        return update

    return check


def check_remove(db: Session, request: Request) -> Request:
    """Reject the removal of a Trigger that does not exist."""
    _trigger(db, _expect(request, TriggerRemoveRequested).trigger_id)
    return request


def check_fire(db: Session, request: Request) -> Request:
    """Reject firing a Trigger that is not on-request, or whose app is not live."""
    fire_request = _expect(request, TriggerFireRequested)
    trigger = _trigger(db, fire_request.trigger_id)
    if trigger.kind != "on_request":
        msg = f"Trigger {trigger.id} is a {trigger.kind} Trigger, not on_request"
        raise TriggerInvalid(msg)
    if db.get_one(AppRow, trigger.app).lifecycle != "live":
        msg = f"{trigger.app} is not live"
        raise TriggerInvalid(msg)
    return fire_request


def create_trigger(db: Session, row: FactRow, request: Request) -> None:
    """Create the Trigger, with id = this Fact's id.

    The registry's is a manifest Trigger, anyone else's a Request's.
    """
    create = _expect(request, TriggerCreateRequested)
    _authorise(row.principal, create.app)
    append(
        db,
        TriggerCreated(
            trigger_id=row.id,
            app=create.app,
            origin="manifest" if row.principal == REGISTRY_PRINCIPAL else "request",
            spec=create.spec,
            next_fire_at=_first_slot(create.spec, row.at),
        ),
        ctx_of(row, TRIGGERS_PRINCIPAL, request_id=row.id).model_copy(
            update={"app": create.app}
        ),
    )


def update_trigger(db: Session, row: FactRow, request: Request) -> None:
    """Replace the spec; the waiting slot moves only if the schedule changed."""
    update = _expect(request, TriggerUpdateRequested)
    trigger = db.get_one(TriggerRow, update.trigger_id)
    if isinstance(update.spec, ScheduleSpec):
        next_fire_at = (
            trigger.next_fire_at
            if _schedule_key(spec_of(trigger)) == _schedule_key(update.spec)
            else _first_slot(update.spec, row.at)
        )
    else:
        next_fire_at = None
    append(
        db,
        TriggerUpdated(
            trigger_id=trigger.id, spec=update.spec, next_fire_at=next_fire_at
        ),
        ctx_of(row, TRIGGERS_PRINCIPAL, request_id=row.id).model_copy(
            update={"app": trigger.app}
        ),
    )


def remove_trigger(db: Session, row: FactRow, request: Request) -> None:
    """Remove a Trigger made by Request; only the registry removes a manifest's."""
    remove = _expect(request, TriggerRemoveRequested)
    trigger = db.get_one(TriggerRow, remove.trigger_id)
    _authorise(row.principal, trigger.app)
    if trigger.origin == "manifest" and row.principal != REGISTRY_PRINCIPAL:
        msg = f"Trigger {trigger.id} is the manifest's: change the manifest"
        raise TriggerDeniedError(msg)
    append(
        db,
        TriggerRemoved(trigger_id=trigger.id),
        ctx_of(row, TRIGGERS_PRINCIPAL, request_id=row.id).model_copy(
            update={"app": trigger.app}
        ),
    )


def make_fire_trigger(router: Router) -> Handler:
    """Fire the on-request Trigger with the Request's params."""

    def fire_trigger(db: Session, row: FactRow, request: Request) -> None:
        fire_request = _expect(request, TriggerFireRequested)
        trigger = db.get_one(TriggerRow, fire_request.trigger_id)
        _authorise(row.principal, trigger.app)
        fire(
            db,
            router,
            trigger,
            values=fire_request.params,
            source=row,
            due_at=None,
            late=False,
            next_fire_at=None,
        )

    return fire_trigger
