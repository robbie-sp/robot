"""The Development app's runtime: what Core calls of it.

Importing it imports Development's tables and registers their projectors.
"""

from typing import TYPE_CHECKING, ClassVar

from pydantic import BaseModel, ConfigDict, JsonValue, ValidationError

import development.models
import development.projectors  # noqa: F401
from core.inbox import InvalidOwnerNote
from core.registry import Detail, NoteField
from development.github_reader import GitHubReader
from development.manager import Manager
from development.models import DevProjectRow, DevTaskRow, OwnerNoteSubject
from development.steps import DevelopmentSessions

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.orm import Session

    from core.registry import InstalledApp, Manifest
    from core.services import Services
    from core.sources import Reader


class DevelopmentConfig(BaseModel):
    """The `[apps.development]` table of `config.toml`.

    `models` names the model for a kind of Step and `lens_models` for a review
    lens; a kind or lens that neither names runs on Core's `pi_model`.
    """

    model_config = ConfigDict(extra="forbid")

    repos: list[str] = ["robbie-sp/robot"]
    validate_max_rounds: int = 2
    base_branch: str = "main"
    models: dict[str, str] = {}
    lens_models: dict[str, str] = {}


class Development:
    """The Development app's runtime: its Manager, Sessions, reader and owner Notes."""

    config_model: ClassVar[type[BaseModel]] = DevelopmentConfig

    def __init__(self, config: DevelopmentConfig) -> None:
        self.config = config
        self.sessions = DevelopmentSessions()
        self.readers: list[Reader] = [GitHubReader()]

    def manager(self, services: Services, manifest: Manifest) -> Manager:
        """Build the Development Manager on this app's config.

        Its Sessions get Core's GitHub Tool here, to check the PRs they report.
        """
        self.sessions.github = services.github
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
        """Reject an owner Note that names no repo, or one not configured."""
        try:
            repo = OwnerNoteSubject.model_validate(subject).repo
        except ValidationError as error:
            msg = f"an owner Note needs a repo: {error}"
            raise InvalidOwnerNote(msg) from error
        if repo not in self.config.repos:
            msg = f"{repo} is not a configured repo"
            raise InvalidOwnerNote(msg)

    def describe_project(self, db: Session, project_id: int) -> list[Detail]:
        """Name the repository the Project changes."""
        project = db.get_one(DevProjectRow, project_id)
        return [Detail(label="Repo", value=project.repo)]

    def describe_task(self, db: Session, task_id: int) -> list[Detail]:
        """Name the Task's branch once it has one, and its pull request once opened."""
        task = db.get_one(DevTaskRow, task_id)
        details: list[Detail] = []
        if task.branch is not None:
            details.append(Detail(label="Branch", value=task.branch))
        if task.pr_number is not None:
            details.append(
                Detail(label="PR", value=f"#{task.pr_number}", url=task.pr_url)
            )
        return details
