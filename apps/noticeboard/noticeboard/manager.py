"""The noticeboard Manager: forwards owner Notes and reports a failed restart."""

from typing import TYPE_CHECKING

from core.client.facts import CoreRestartFailed
from core.history import FactContext, FactRow, payload_of
from core.inbox import (
    NoteForwardRequested,
    NoteRaised,
    NoteRaiseRequested,
    NoteResponse,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.registry import Manifest
    from core.services import Services
    from noticeboard.app import NoticeboardConfig

OWNER = "owner"
CORE_RESTART_FAILED = "Core restart failed"
ACKNOWLEDGE = NoteResponse(id="acknowledge", label="Acknowledge")


class Manager:
    """The noticeboard's Manager: a subscriber reacting under `manager:noticeboard`.

    It forwards each owner Note raised to the noticeboard to the app in
    `route_to`, and tells the owner when updating Core for a restart failed.
    """

    name = "manager:noticeboard"

    def __init__(
        self, services: Services, manifest: Manifest, config: NoticeboardConfig
    ) -> None:
        self.services = services
        self.manifest = manifest
        self.config = config

    def handle(self, db: Session, fact: FactRow) -> None:
        """React to `fact` if it is an owner Note for this app or a failed restart."""
        payload = payload_of(fact)
        if isinstance(payload, NoteRaised):
            if payload.raised_by == OWNER and payload.app == self.manifest.name:
                self._submit(
                    db,
                    NoteForwardRequested(
                        note_id=payload.note_id, to_app=self.config.route_to
                    ),
                )
        elif isinstance(payload, CoreRestartFailed):
            self._submit(
                db,
                NoteRaiseRequested(
                    kind="info",
                    title=CORE_RESTART_FAILED,
                    body_md=(
                        "Updating Core for the restart failed; Core is still "
                        "running:\n\n" + payload.error
                    ),
                    responses=[ACKNOWLEDGE],
                    priority="low",
                ),
            )

    def _submit(
        self, db: Session, request: NoteForwardRequested | NoteRaiseRequested
    ) -> None:
        self.services.router.submit(
            db, request, FactContext(principal=self.name, app=self.manifest.name)
        )
