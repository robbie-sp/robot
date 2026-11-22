"""sources: items, originators, trust assignment and the sweep schedule.

An item's id is the id of its `ItemArrived` Fact; the payload omits it (the id is
its own Fact id), as with a Task's id in `work`. Readers report each item's
originator; only `sweep` assigns a trust level, from `originators`.

Importing this package registers the projectors of every sources Fact.
"""

from core.sources.facts import (
    ItemArrived,
    ItemKind,
    ItemsHandled,
    ItemsMarkHandledRequested,
    SweepRequested,
    TrustLevel,
)
from core.sources.models import ItemRow, OriginatorRow
from core.sources.register import register
from core.sources.schedule import SweepSchedule
from core.sources.sweep import SELF_ECHO_MARKER, open_pr_tasks, sweep
from core.sources.trust import seed_owner, trust_level

__all__ = [
    "SELF_ECHO_MARKER",
    "ItemArrived",
    "ItemKind",
    "ItemRow",
    "ItemsHandled",
    "ItemsMarkHandledRequested",
    "OriginatorRow",
    "SweepRequested",
    "SweepSchedule",
    "TrustLevel",
    "open_pr_tasks",
    "register",
    "seed_owner",
    "sweep",
    "trust_level",
]
