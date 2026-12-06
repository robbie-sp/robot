from dataclasses import dataclass
from typing import TYPE_CHECKING

from core.db import transaction

if TYPE_CHECKING:
    from contextlib import AbstractContextManager

    from sqlalchemy import Engine
    from sqlalchemy.orm import Session

    from core.client.restart import RestartCoordinator
    from core.config import Config
    from core.history import Bus
    from core.registry import InstalledApp
    from core.route import Router
    from core.sources import SweepHealth
    from core.tools.github import GitHubTool


@dataclass
class Services:
    """What Core's components share: config, engine, Bus, Router, GitHub Tool, apps.

    `front_door` names the app that receives owner Notes not about a Project;
    `sweep_health` is how the sweeps have gone; `restart` starts Core's update,
    now or once no Session runs.
    """

    config: Config
    engine: Engine
    bus: Bus
    router: Router
    github: GitHubTool
    apps: dict[str, InstalledApp]
    front_door: str
    sweep_health: SweepHealth
    restart: RestartCoordinator

    def transaction(
        self, *, immediate: bool = False
    ) -> AbstractContextManager[Session]:
        """Open a transaction that wakes the Bus on commit.

        `immediate` takes the write lock first, so every read sees one state.
        """
        return transaction(self.engine, self.bus, immediate=immediate)
