from typing import TYPE_CHECKING

from core.triggers.facts import (
    TriggerCreateRequested,
    TriggerFireRequested,
    TriggerRemoveRequested,
    TriggerUpdateRequested,
)
from core.triggers.handlers import (
    check_fire,
    check_remove,
    create_trigger,
    make_create_check,
    make_fire_trigger,
    make_update_check,
    remove_trigger,
    update_trigger,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from core.registry import InstalledApp
    from core.route import Router


def register(router: Router, apps: Mapping[str, InstalledApp]) -> None:
    """Register the Trigger Requests' handlers; Task types come from `apps`."""
    router.register(
        TriggerCreateRequested, create_trigger, validate=make_create_check(apps)
    )
    router.register(
        TriggerUpdateRequested, update_trigger, validate=make_update_check(apps)
    )
    router.register(TriggerRemoveRequested, remove_trigger, validate=check_remove)
    router.register(
        TriggerFireRequested, make_fire_trigger(router), validate=check_fire
    )
