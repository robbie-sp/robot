"""sources: items, trust assignment, the sweep and its schedule.

An item's id is the id of its `ItemArrived` Fact; the payload omits it (the id is
its own Fact id), as with a Task's id in `work`. Apps bring the readers; readers
report each item's originator; only `sweep` assigns a trust level, from
Policy's originator list.

Importing this package registers the projectors of every sources Fact.
"""

from core.sources.facts import (
    ItemArrived,
    ItemsHandled,
    ItemsMarkHandledRequested,
    SweepRequested,
)
from core.sources.health import SweepHealth
from core.sources.models import ItemRow
from core.sources.originators import OriginatorTrusted, OriginatorTrustRequested
from core.sources.readers import ItemBatch, RawItem, Reader, ReadResult
from core.sources.register import register
from core.sources.schedule import SweepSchedule
from core.sources.sweep import (
    SELF_ECHO_MARKER,
    SweepResult,
    installed_readers,
    record_items,
    run_sweep,
    sweep,
)

__all__ = [
    "SELF_ECHO_MARKER",
    "ItemArrived",
    "ItemBatch",
    "ItemRow",
    "ItemsHandled",
    "ItemsMarkHandledRequested",
    "OriginatorTrustRequested",
    "OriginatorTrusted",
    "RawItem",
    "ReadResult",
    "Reader",
    "SweepHealth",
    "SweepRequested",
    "SweepResult",
    "SweepSchedule",
    "installed_readers",
    "record_items",
    "register",
    "run_sweep",
    "sweep",
]
