from typing import TYPE_CHECKING, ClassVar, Protocol, runtime_checkable

from pydantic import BaseModel

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue
    from sqlalchemy.orm import Session

    from core.inbox.notes import NoteLink
    from core.registry.apps import InstalledApp
    from core.registry.manifest import Manifest
    from core.services import Services
    from core.sources import Reader
    from core.work import SequencedManager, StepRow
    from core.work.sessions.app import SessionApp


class Detail(BaseModel):
    """One fact an app shows about its Project or Task: a label, a value, a link."""

    label: str
    value: str
    url: str | None = None


class NoteField(BaseModel):
    """One field of the owner's raise form, with its choices if it has any."""

    name: str
    label: str
    choices: list[str] | None = None


class DocumentOut(BaseModel):
    """One version of an app's working document, as the client lists it."""

    id: int
    task_id: int | None
    kind: str
    version: int
    state: str


@runtime_checkable
class DocumentSource(Protocol):
    """An app that keeps working documents for its Projects.

    Optional: an app without it has none, and Core does not learn their kinds
    or where they are stored.
    """

    def list_documents(self, db: Session, project_id: int) -> list[DocumentOut]:
        """List every version of the Project's documents."""
        ...

    def read_document(self, db: Session, project_id: int, doc_id: int) -> str | None:
        """Return the markdown of a version of this Project's, or None if absent."""
        ...


@runtime_checkable
class NoteLinkSource(Protocol):
    """An app that adds its own links to the header of a Note about its work.

    Optional: an app without it has the Project and Task links Core builds.
    """

    def note_links(
        self, db: Session, project_id: int | None, task_id: int | None
    ) -> list[NoteLink]:
        """List the links for a Note about this Project or Task; absent ones omitted."""
        ...


@runtime_checkable
class StepDeferrer(Protocol):
    """An app that may hold back a pending Step of its own.

    Optional: an app without it defers none. A deferred Step stays pending, takes
    no Session slot, is not listed as queued and holds back no other Step.
    """

    def defers(self, db: Session, step: StepRow) -> bool:
        """Whether the pending `step` is not to start yet."""
        ...


class AppRuntime(Protocol):
    """Everything Core calls of an app; the manifest's `runtime` names its class.

    Core validates the app's `[apps.<name>]` config table with `config_model`
    and passes the result to the constructor.
    """

    config_model: ClassVar[type[BaseModel]]
    sessions: SessionApp
    readers: Sequence[Reader]

    def __init__(self, config: BaseModel) -> None:
        """Build the runtime from the app's validated config."""
        ...

    def manager(self, services: Services, manifest: Manifest) -> SequencedManager:
        """Build the app's Manager."""
        ...

    def owner_note_fields(self, apps: Mapping[str, InstalledApp]) -> list[NoteField]:
        """List the fields of an owner Note raised to this app."""
        ...

    def check_owner_note(
        self,
        db: Session,
        subject: dict[str, JsonValue],
        apps: Mapping[str, InstalledApp],
    ) -> None:
        """Raise `InvalidOwnerNote` if `subject` is not a valid owner Note here."""
        ...

    def describe_project(self, db: Session, project_id: int) -> list[Detail]:
        """Describe one of the app's Projects for the client."""
        ...

    def describe_task(self, db: Session, task_id: int) -> list[Detail]:
        """Describe one of the app's Tasks for the client."""
        ...
