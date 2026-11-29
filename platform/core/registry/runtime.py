from typing import TYPE_CHECKING, ClassVar, Protocol

from pydantic import BaseModel

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue
    from sqlalchemy.orm import Session

    from core.registry.apps import InstalledApp
    from core.registry.manifest import Manifest
    from core.services import Services
    from core.sources import Reader
    from core.work import SequencedManager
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
