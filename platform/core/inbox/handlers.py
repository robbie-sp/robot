from typing import TYPE_CHECKING

from core.history import FactRow, append, ctx_of
from core.inbox.models import NoteRow
from core.inbox.notes import (
    NoteAnswered,
    NoteAnswerRequested,
    NoteCleared,
    NoteClearRequested,
    NoteRaised,
    NoteRaiseRequested,
    NoteResponse,
)
from core.route import Request, Router

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from sqlalchemy.orm import Session

    from core.registry import InstalledApp

OWNER = "owner"
INBOX_PRINCIPAL = "core:inbox"


class NoteNotOpen(Exception):  # noqa: N818
    """The Note is not open, so it can be neither answered nor cleared."""


class InvalidNoteResponse(ValueError):  # noqa: N818
    """The response is not one of the Note's own, or its text is missing."""


class InvalidOwnerNote(ValueError):  # noqa: N818
    """An owner Note names no valid target, or more than one."""


def _open_note(db: Session, note_id: int) -> NoteRow:
    note = db.get_one(NoteRow, note_id)
    if note.state != "open":
        msg = f"Note {note_id} is {note.state}, not open"
        raise NoteNotOpen(msg)
    return note


def _expect[R: Request](request: Request, request_type: type[R]) -> R:
    if not isinstance(request, request_type):
        msg = f"expected {request_type.__name__}, got {type(request).__name__}"
        raise TypeError(msg)
    return request


def make_raise_handler(
    apps: Mapping[str, InstalledApp],
    front_door: str,
    project_is_active: Callable[[Session, int], bool],
) -> Callable[[Session, FactRow, Request], None]:
    """Build the NoteRaiseRequested handler; owner Notes go to the `front_door` app.

    The front-door app's runtime checks an owner Note's `target_repo`.
    """

    def check_owner_target(db: Session, request: NoteRaiseRequested) -> None:
        if (request.target_repo is None) == (request.target_project_id is None):
            msg = "an owner Note needs exactly one of target_repo and target_project_id"
            raise InvalidOwnerNote(msg)
        if request.target_repo is not None:
            apps[front_door].runtime.check_owner_note(
                db, {"repo": request.target_repo}, apps
            )
        if request.target_project_id is not None and not project_is_active(
            db, request.target_project_id
        ):
            msg = f"Project {request.target_project_id} is not active"
            raise InvalidOwnerNote(msg)

    def raise_note(db: Session, row: FactRow, request: Request) -> None:
        raise_request = _expect(request, NoteRaiseRequested)
        if row.principal == OWNER:
            check_owner_target(db, raise_request)
            app = front_door
        elif row.app is None:
            msg = "a Manager's Note needs an app"
            raise ValueError(msg)
        else:
            app = row.app
        append(
            db,
            NoteRaised(
                note_id=row.id,
                raised_by=row.principal,
                app=app,
                kind=raise_request.kind,
                title=raise_request.title,
                body_md=raise_request.body_md,
                responses=raise_request.responses,
                priority=raise_request.priority,
                provenance=raise_request.provenance,
                project_id=raise_request.project_id,
                task_id=raise_request.task_id,
                request_id=raise_request.request_id,
                target_repo=raise_request.target_repo,
                target_project_id=raise_request.target_project_id,
            ),
            ctx_of(row, INBOX_PRINCIPAL, request_id=row.id),
        )

    return raise_note


def make_answer_handler(router: Router) -> Callable[[Session, FactRow, Request], None]:
    """Build the NoteAnswerRequested handler, deciding the held Request via `router`."""

    def answer(db: Session, row: FactRow, request: Request) -> None:
        answer_request = _expect(request, NoteAnswerRequested)
        note = _open_note(db, answer_request.note_id)
        responses = {r["id"]: NoteResponse(**r) for r in note.responses}
        if answer_request.response not in responses:
            msg = f"{answer_request.response} is not a response of Note {note.id}"
            raise InvalidNoteResponse(msg)
        takes_text = responses[answer_request.response].takes_text
        if takes_text != (answer_request.text is not None):
            msg = f"response {answer_request.response} {
                'needs' if takes_text else 'takes no'
            } text"
            raise InvalidNoteResponse(msg)
        append(
            db,
            NoteAnswered(
                note_id=note.id,
                response=answer_request.response,
                text=answer_request.text,
            ),
            ctx_of(row, INBOX_PRINCIPAL, request_id=row.id),
        )
        if note.request_id is not None:
            if answer_request.response == "approve":
                router.approve(db, note.request_id)
            else:
                router.decline(
                    db, note.request_id, answer_request.response, answer_request.text
                )

    return answer


def clear(db: Session, row: FactRow, request: Request) -> None:
    """Clear an open Note."""
    clear_request = _expect(request, NoteClearRequested)
    note = _open_note(db, clear_request.note_id)
    append(
        db,
        NoteCleared(
            note_id=note.id, reason=clear_request.reason, link=clear_request.link
        ),
        ctx_of(row, INBOX_PRINCIPAL, request_id=row.id),
    )
