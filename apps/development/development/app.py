"""The Development app's runtime: what Core calls of it.

Importing it imports Development's tables and registers their projectors.
"""

from typing import TYPE_CHECKING, ClassVar

from pydantic import BaseModel, ConfigDict, JsonValue

import development.models
import development.projectors  # noqa: F401
from core.inbox import InvalidOwnerNote
from core.registry import Detail, NoteField
from development.manager import Manager
from development.steps import DevelopmentSessions

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.orm import Session

    from core.registry import InstalledApp, Manifest
    from core.services import Services


class DevelopmentConfig(BaseModel):
    """The `[apps.development]` table of `config.toml`."""

    model_config = ConfigDict(extra="forbid")

    repos: list[str] = ["robbie-sp/robot"]
    validate_max_rounds: int = 2
    base_branch: str = "main"


class Development:
    """The Development app's runtime: its Manager, Sessions and owner Notes."""

    config_model: ClassVar[type[BaseModel]] = DevelopmentConfig

    def __init__(self, config: DevelopmentConfig) -> None:
        self.config = config
        self.sessions = DevelopmentSessions()
        self.readers: list[object] = []

    def manager(self, services: Services, manifest: Manifest) -> Manager:
        """Build the Development Manager on this app's config."""
        return Manager(services, manifest, self.config)

    def owner_note_fields(
        self,
        apps: Mapping[str, InstalledApp],  # noqa: ARG002 (the runtime contract)
    ) -> list[NoteField]:
        """Ask an owner Note for the repository its Project changes."""
        return [NoteField(name="repo", label="Repository", choices=self.config.repos)]

    def check_owner_note(
        self,
        db: Session,  # noqa: ARG002 (the runtime contract)
        subject: dict[str, JsonValue],
        apps: Mapping[str, InstalledApp],  # noqa: ARG002
    ) -> None:
        """Reject an owner Note whose repo is not one of the configured repos."""
        if subject["repo"] not in self.config.repos:
            msg = f"{subject['repo']} is not a configured repo"
            raise InvalidOwnerNote(msg)

    def describe_project(self, db: Session, project_id: int) -> list[Detail]:  # noqa: ARG002
        """No details yet."""
        return []

    def describe_task(self, db: Session, task_id: int) -> list[Detail]:  # noqa: ARG002
        """No details yet."""
        return []
