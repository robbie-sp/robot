from dataclasses import dataclass
from typing import TYPE_CHECKING

from core.db import transaction

if TYPE_CHECKING:
    from contextlib import AbstractContextManager

    from sqlalchemy import Engine
    from sqlalchemy.orm import Session

    from core.config import Config
    from core.history import Bus
    from core.registry import InstalledApp
    from core.route import Router
    from core.tools.github import GitHubTool


@dataclass
class Services:
    """What Core's components share: config, engine, Bus, Router, GitHub Tool, apps.

    `front_door` names the app that receives owner Notes not about a Project.
    """

    config: Config
    engine: Engine
    bus: Bus
    router: Router
    github: GitHubTool
    apps: dict[str, InstalledApp]
    front_door: str

    def transaction(self) -> AbstractContextManager[Session]:
        """Open a transaction that wakes the Bus on commit."""
        return transaction(self.engine, self.bus)
