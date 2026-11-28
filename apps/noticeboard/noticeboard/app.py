"""The noticeboard app's runtime: what Core calls of it."""

from typing import TYPE_CHECKING, ClassVar

from pydantic import BaseModel, ConfigDict, JsonValue

from noticeboard.manager import Manager

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from sqlalchemy.orm import Session

    from core.registry import Detail, InstalledApp, Manifest, NoteField
    from core.services import Services
    from core.sources import Reader
    from core.work.sessions.app import BaseOutcome, SessionSpec
    from core.work.steps.models import StepRow


class NoticeboardConfig(BaseModel):
    """The `[apps.noticeboard]` table of `config.toml`."""

    model_config = ConfigDict(extra="forbid")

    route_to: str = "development"


class NoSessions:
    """The noticeboard runs no Steps, so Core never asks it for a Session."""

    def prepare_workdir(self, services: Services, step_id: int) -> Path:
        """Fail: the noticeboard has no Step kinds."""
        msg = f"the noticeboard runs no Steps (Step {step_id})"
        raise NotImplementedError(msg)

    def spec(
        self, db: Session, step: StepRow, workdir: Path, outcome_path: Path
    ) -> SessionSpec:
        """Fail: the noticeboard has no Step kinds."""
        msg = f"the noticeboard runs no Steps (Step {step.id})"
        raise NotImplementedError(msg)

    def parse_outcome(self, db: Session, step: StepRow, data: object) -> BaseOutcome:
        """Fail: the noticeboard has no Step kinds."""
        msg = f"the noticeboard runs no Steps (Step {step.id})"
        raise NotImplementedError(msg)


class Noticeboard:
    """The front door: forwards each owner Note to the `route_to` app."""

    config_model: ClassVar[type[BaseModel]] = NoticeboardConfig

    def __init__(self, config: NoticeboardConfig) -> None:
        self.config = config
        self.sessions = NoSessions()
        self.readers: list[Reader] = []

    def manager(self, services: Services, manifest: Manifest) -> Manager:
        """Build the noticeboard Manager.

        Raises ValueError unless `route_to` names another installed app, so a
        bad config stops Core from starting, and fails pre-flight.
        """
        route_to = self.config.route_to
        if route_to == manifest.name or route_to not in services.apps:
            msg = (
                f"[apps.{manifest.name}] route_to = {route_to!r} must name another "
                f"installed app: one of {sorted(set(services.apps) - {manifest.name})}"
            )
            raise ValueError(msg)
        return Manager(services, manifest, self.config)

    def owner_note_fields(self, apps: Mapping[str, InstalledApp]) -> list[NoteField]:
        """Ask for what the `route_to` app asks of an owner Note."""
        return apps[self.config.route_to].runtime.owner_note_fields(apps)

    def check_owner_note(
        self,
        db: Session,
        subject: dict[str, JsonValue],
        apps: Mapping[str, InstalledApp],
    ) -> None:
        """Let the `route_to` app reject an invalid owner Note."""
        apps[self.config.route_to].runtime.check_owner_note(db, subject, apps)

    def describe_project(self, db: Session, project_id: int) -> list[Detail]:
        """Fail: the noticeboard has no Projects."""
        msg = f"the noticeboard has no Projects (Project {project_id})"
        raise NotImplementedError(msg)

    def describe_task(self, db: Session, task_id: int) -> list[Detail]:
        """Fail: the noticeboard has no Tasks."""
        msg = f"the noticeboard has no Tasks (Task {task_id})"
        raise NotImplementedError(msg)
