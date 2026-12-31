from typing import TYPE_CHECKING

from pydantic import ValidationError

from core.history import FACT_TYPES, FactRow, append, ctx_of
from core.inbox.envelope import build_envelope
from core.inbox.models import NoteRow
from core.inbox.names import reject_bare_task_number
from core.inbox.notes import (
    NoteAnswered,
    NoteAnswerRequested,
    NoteCleared,
    NoteClearRequested,
    NoteForwarded,
    NoteForwardRequested,
    NoteRaised,
    NoteRaiseRequested,
    NoteRequest,
    NoteResponse,
)
from core.inbox.templates import check_template
from core.policy import NOTE_CARRIED_REQUESTS
from core.route import Request, RequestRow, Router
from core.work.projects.models import ProjectRow
from core.work.tasks.models import TaskRow

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from sqlalchemy.orm import Session

    from core.registry import InstalledApp

OWNER = "owner"
INBOX_PRINCIPAL = "core:inbox"


class NoteNotOpen(Exception):  # noqa: N818
    """The Note is not open, so it can be neither answered nor cleared."""


class InvalidNoteResponse(ValueError):  # noqa: N818
    """A response is not the Note's own, has wrong text, or carries a bad Request."""


class InvalidOwnerNote(ValueError):  # noqa: N818
    """An owner Note's subject is invalid, or its Project is not active."""


class NoteNotForwardable(ValueError):  # noqa: N818
    """The Note is not forwardable by the requester, or `to_app` is not installed."""


def _titles_of(db: Session, request: NoteRaiseRequested) -> list[str]:
    """Return the titles of the Note's Project and Task, the longest first."""
    rows = [
        None if request.project_id is None else db.get(ProjectRow, request.project_id),
        None if request.task_id is None else db.get(TaskRow, request.task_id),
    ]
    titles = [row.title for row in rows if row is not None]
    return sorted(titles, key=len, reverse=True)


def _reject_bare_task_numbers(db: Session, request: NoteRaiseRequested) -> None:
    """Refuse a Manager's Note that names a Task by number alone.

    `body_md` is not checked: it quotes documents, which may say "Task 3". Nor
    is the title of the Note's Project or Task where a text quotes it: the owner
    may have written it, and it is not the Manager's wording. The longest title
    is taken out first, since one may hold the other.
    """
    texts = {"title": request.title, "why": request.why or ""}
    texts["exact_action"] = request.exact_action or ""
    for response in request.responses:
        texts[f"label of response {response.id}"] = response.label
        texts[f"starts of response {response.id}"] = response.starts or ""
    titles = _titles_of(db, request)
    for field, text in texts.items():
        wording = text
        for title in titles:
            # A word character, so that what stood beside the title stays joined.
            wording = wording.replace(title, "_")
        reject_bare_task_number(wording, field)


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


def _carried_request(note_request: NoteRequest) -> Request:
    """Build the Request a Note response carries from its type name and payload.

    Only a type in `NOTE_CARRIED_REQUESTS` may be carried, since answering
    submits it as the owner.
    """
    if note_request.type not in NOTE_CARRIED_REQUESTS:
        msg = f"a Note response may not carry {note_request.type}"
        raise InvalidNoteResponse(msg)
    try:
        request = FACT_TYPES[note_request.type].model_validate(note_request.payload)
    except ValidationError as error:
        msg = f"invalid {note_request.type} payload: {error}"
        raise InvalidNoteResponse(msg) from error
    if not isinstance(request, Request):
        msg = f"{note_request.type} is not a Request"
        raise InvalidNoteResponse(msg)
    return request


def _manager_note_app(db: Session, row: FactRow, request: NoteRaiseRequested) -> str:
    """Return the app of a Manager's Note: the Manager's own.

    A Note holding a Request (`request_id`) may hold only a held Request of
    that app; anything else raises ValueError.
    """
    if row.app is None:
        msg = "a Manager's Note needs an app"
        raise ValueError(msg)
    if request.request_id is None:
        return row.app
    held = db.get_one(RequestRow, request.request_id)
    if held.state != "held":
        msg = f"Request {held.id} is {held.state}, not held: no Note can hold it"
        raise ValueError(msg)
    if held.app != row.app:
        msg = f"Request {held.id} is {held.app}'s: a Note of {row.app} cannot hold it"
        raise ValueError(msg)
    return row.app


def make_raise_handler(
    apps: Mapping[str, InstalledApp],
    front_door: str,
    noteable_project_app: Callable[[Session, int], str | None],
) -> Callable[[Session, FactRow, Request], None]:
    """Build the NoteRaiseRequested handler.

    An owner Note about a Project goes to that Project's app. Any other goes to
    the `front_door` app, whose runtime first checks the Note's `subject`.
    """

    def owner_note_app(db: Session, request: NoteRaiseRequested) -> str:
        if request.request_id is not None:
            msg = "an owner Note takes no request_id: it holds no Request"
            raise InvalidOwnerNote(msg)
        if request.target_project_id is None:
            apps[front_door].runtime.check_owner_note(db, request.subject, apps)
            return front_door
        if request.subject:
            msg = "an owner Note about a Project takes no subject"
            raise InvalidOwnerNote(msg)
        app = noteable_project_app(db, request.target_project_id)
        if app is None:
            msg = f"Project {request.target_project_id} is abandoned or missing"
            raise InvalidOwnerNote(msg)
        return app

    def raise_note(db: Session, row: FactRow, request: Request) -> None:
        raise_request = _expect(request, NoteRaiseRequested)
        envelope = None
        for response in raise_request.responses:
            if response.request is not None:
                _carried_request(response.request)
        if row.principal == OWNER:
            app = owner_note_app(db, raise_request)
        else:
            app = _manager_note_app(db, row, raise_request)
            check_template(raise_request)
            _reject_bare_task_numbers(db, raise_request)
            envelope = build_envelope(db, apps, app, raise_request)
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
                subject=raise_request.subject,
                target_project_id=raise_request.target_project_id,
                why=raise_request.why,
                exact_action=raise_request.exact_action,
                envelope=envelope,
            ),
            ctx_of(row, INBOX_PRINCIPAL, request_id=row.id),
        )

    return raise_note


def make_answer_handler(router: Router) -> Callable[[Session, FactRow, Request], None]:
    """Build the NoteAnswerRequested handler, submitting and deciding via `router`.

    A response that carries a Request submits it as the owner; a Note that
    holds a Request approves it when the response approves and declines it otherwise.
    """

    def answer(db: Session, row: FactRow, request: Request) -> None:
        answer_request = _expect(request, NoteAnswerRequested)
        note = _open_note(db, answer_request.note_id)
        responses = {r["id"]: NoteResponse(**r) for r in note.responses}
        if answer_request.response not in responses:
            msg = f"{answer_request.response} is not a response of Note {note.id}"
            raise InvalidNoteResponse(msg)
        response = responses[answer_request.response]
        takes_text = response.takes_text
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
        if response.request is not None:
            router.submit(db, _carried_request(response.request), ctx_of(row, OWNER))
        if note.request_id is not None:
            if response.approves or answer_request.response == "approve":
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


def make_forward_handler(
    apps: Mapping[str, InstalledApp],
) -> Callable[[Session, FactRow, Request], None]:
    """Build the NoteForwardRequested handler.

    Only the Manager of the Note's current app may forward it, and only an open
    owner Note, to an installed app.
    """

    def forward(db: Session, row: FactRow, request: Request) -> None:
        forward_request = _expect(request, NoteForwardRequested)
        note = db.get_one(NoteRow, forward_request.note_id)
        if note.state != "open" or note.raised_by != OWNER:
            msg = f"Note {note.id} is not an open owner Note"
            raise NoteNotForwardable(msg)
        if note.app != row.app:
            msg = f"Note {note.id} belongs to {note.app}, not {row.app}"
            raise NoteNotForwardable(msg)
        if forward_request.to_app not in apps:
            msg = f"{forward_request.to_app} is not an installed app"
            raise NoteNotForwardable(msg)
        append(
            db,
            NoteForwarded(
                note_id=note.id, from_app=note.app, to_app=forward_request.to_app
            ),
            ctx_of(row, INBOX_PRINCIPAL, request_id=row.id),
        )

    return forward
