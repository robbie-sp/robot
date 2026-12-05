"""Make an app's manifest Triggers the rows of `triggers`, through the route."""

from typing import TYPE_CHECKING

from sqlalchemy import select

from core.history import FactContext
from core.triggers.facts import (
    TriggerCreateRequested,
    TriggerRemoveRequested,
    TriggerUpdateRequested,
)
from core.triggers.handlers import REGISTRY_PRINCIPAL
from core.triggers.models import TriggerRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.registry import Manifest
    from core.route import Router


def sync(db: Session, router: Router, manifest: Manifest) -> None:
    """Create, update and remove the app's manifest rows to match `manifest`.

    A row whose stored spec already equals the manifest's is left alone, so a
    restart makes no Facts and keeps `next_fire_at`; Triggers made by Request are
    not touched.
    """
    ctx = FactContext(principal=REGISTRY_PRINCIPAL, app=manifest.name)
    rows = {
        row.name: row
        for row in db.scalars(select(TriggerRow).where(TriggerRow.app == manifest.name))
    }
    declared = {spec.name for spec in manifest.triggers}
    for spec in manifest.triggers:
        row = rows.get(spec.name)
        if row is None:
            router.submit(db, TriggerCreateRequested(app=manifest.name, spec=spec), ctx)
        elif row.spec != spec.model_dump(mode="json"):
            router.submit(db, TriggerUpdateRequested(trigger_id=row.id, spec=spec), ctx)
    for name, row in rows.items():
        if name not in declared and row.origin == "manifest":
            router.submit(db, TriggerRemoveRequested(trigger_id=row.id), ctx)
