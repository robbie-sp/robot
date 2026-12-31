"""The Development app's runtime: what Core calls of it.

Importing it imports Development's tables and registers their projectors.
"""

from typing import TYPE_CHECKING, ClassVar

from pydantic import BaseModel, JsonValue, ValidationError

import development.models
import development.projectors  # noqa: F401
from core.inbox import InvalidOwnerNote, NoteLink
from core.registry import Detail, DocumentOut, NoteField
from core.work import TaskRow
from development import base_checks, documents, imports
from development.config import DevelopmentConfig
from development.github_reader import GitHubReader
from development.manager import Manager
from development.manager.links import note_links
from development.models import (
    DevDocumentRow,
    DevProjectRow,
    DevTaskRow,
    OwnerNoteSubject,
)
from development.steps import DevelopmentSessions

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.orm import Session

    from core.registry import InstalledApp, Manifest
    from core.services import Services
    from core.sources import Reader
    from core.work import StepRow


class Development:
    """The Development app's runtime: its Manager, Sessions, reader and owner Notes.

    It defers execute Steps while their repository's base branch is red.
    """

    config_model: ClassVar[type[BaseModel]] = DevelopmentConfig

    def __init__(self, config: DevelopmentConfig) -> None:
        self.config = config
        self.sessions = DevelopmentSessions(config)
        self.readers: list[Reader] = [GitHubReader()]

    def manager(self, services: Services, manifest: Manifest) -> Manager:
        """Build the Development Manager on this app's config.

        Its Sessions get Core's GitHub Tool here, to check the PRs they report, and
        the artifacts directory their documents are read from. The bundled designs
        of Projects that predate documents are imported.
        """
        self.sessions.github = services.github
        manager = Manager(services, manifest, self.config)
        self.sessions.artifacts = manager.artifacts
        imports.import_designs(services, manager)
        return manager

    def defers(self, db: Session, step: StepRow) -> bool:
        """Hold back an execute Step while its Project's base branch is red."""
        return step.kind == "execute" and base_checks.base_is_red(db, step.project_id)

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
        if task.base_task_id is not None:
            beneath = db.get_one(TaskRow, task.base_task_id)
            details.append(Detail(label="Stacked on", value=f"Task {beneath.position}"))
        if task.branch is not None:
            details.append(Detail(label="Branch", value=task.branch))
        if task.pr_number is not None:
            details.append(
                Detail(label="PR", value=f"#{task.pr_number}", url=task.pr_url)
            )
        return details

    def note_links(
        self, db: Session, project_id: int | None, task_id: int | None
    ) -> list[NoteLink]:
        """List the design, plan and diff links of a Note about this work."""
        return note_links(db, project_id, task_id)

    def list_documents(self, db: Session, project_id: int) -> list[DocumentOut]:
        """List every version of the Project's documents."""
        return [
            DocumentOut(
                id=row.id,
                task_id=row.task_id,
                kind=row.kind,
                version=row.version,
                state=row.state,
            )
            for row in documents.versions(db, project_id)
        ]

    def read_document(self, db: Session, project_id: int, doc_id: int) -> str | None:
        """Return the markdown of a version of this Project's; None if it is not."""
        row = db.get(DevDocumentRow, doc_id)
        if row is None or row.project_id != project_id:
            return None
        return row.body
