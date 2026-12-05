from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy import select

from core.config import Config
from core.history import FactContext, FactRow, append
from core.sources import ItemArrived
from core.triggers.models import TriggerRow
from core.triggers.scheduler import Scheduler
from core.wiring import build_services
from core.work import TaskRow

if TYPE_CHECKING:
    from core.sources.facts import TrustLevel

TICKER_APPS = Path(__file__).resolve().parent / "fixture_trigger_apps"
OWNER = FactContext(principal="owner", app="ticker")
MANAGER = FactContext(principal="manager:ticker", app="ticker")
T0 = datetime(2026, 12, 1, 6, 0, tzinfo=UTC)


class Ticker:
    """Services of the ticker fixture app (its manifest Triggers installed)."""

    def __init__(self, tmp_path):
        self.config = Config(runtime_dir=tmp_path / "runtime", apps_dir=TICKER_APPS)
        self.services = build_services(self.config)
        self.router = self.services.router
        self.scheduler = Scheduler(self.services)

    def trigger(self, db, name):
        return db.scalars(select(TriggerRow).where(TriggerRow.name == name)).one()

    def move(self, db, name, next_fire_at):
        """Put a schedule Trigger's slot at `next_fire_at` (a clock to test with)."""
        self.trigger(db, name).next_fire_at = next_fire_at
        db.flush()


def fact_types(db, *types):
    query = select(FactRow.type).order_by(FactRow.id)
    if types:
        query = query.where(FactRow.type.in_(types))
    return list(db.scalars(query))


def titles(db):
    return list(db.scalars(select(TaskRow.title).order_by(TaskRow.id)))


def arrive(
    db,
    *,
    channel="github",
    trust: TrustLevel = "trusted",
    originator="rob",
    task_id=None,
):
    """Append an `ItemArrived` Fact; return its row."""
    external = f"{channel}:{len(fact_types(db, 'ItemArrived'))}"
    return append(
        db,
        ItemArrived(
            channel=channel,
            kind="issue",
            external_id=external,
            project_id=None,
            task_id=task_id,
            originator=originator,
            verified=True,
            trust_level=trust,
            body="Please look",
            url="https://example.test/1",
            path=None,
            line=None,
            handled=False,
        ),
        FactContext(principal="core:sources", task_id=task_id),
    )
