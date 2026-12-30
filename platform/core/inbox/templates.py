"""The four Note templates and the check that a Note's responses fit its own.

A Manager's Note is an Info, a Question, a Decide or a Review. Each answers
differently, so Core refuses a Note whose responses do not fit before it is
raised.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.inbox.notes import NoteRaiseRequested


class InvalidNoteTemplate(ValueError):  # noqa: N818
    """A Note's responses do not fit its template."""


def _refuse(kind: str, problem: str) -> None:
    msg = f"a {kind} Note {problem}"
    raise InvalidNoteTemplate(msg)


def _check_info(request: NoteRaiseRequested) -> None:
    responses = request.responses
    if not responses or any(r.starts for r in responses):
        _refuse("info", "needs a response, and none may have `starts`")


def _check_why(request: NoteRaiseRequested) -> None:
    """Refuse a Note about a Project or Task that does not say why it is raised."""
    named = request.project_id is not None or request.task_id is not None
    if named and not (request.why or "").strip():
        _refuse(request.kind or "", "about a Project or Task needs a `why` line")


def _check_question(request: NoteRaiseRequested) -> None:
    _check_why(request)
    if sum(r.takes_text for r in request.responses) != 1:
        _refuse("question", "needs exactly one response that takes text")


def _check_decide(request: NoteRaiseRequested) -> None:
    _check_why(request)
    responses = request.responses
    if len(responses) < 2:  # noqa: PLR2004
        _refuse("decide", "needs at least two responses")
    unstarted = [r.id for r in responses if not r.starts]
    if unstarted:
        _refuse("decide", f"needs `starts` on every response; missing on {unstarted}")
    if request.request_id is not None and not request.exact_action:
        _refuse("decide", "that holds a Request needs an `exact_action`")


def _check_review(request: NoteRaiseRequested) -> None:
    _check_why(request)
    by_id = {r.id: r for r in request.responses}
    if "approve" not in by_id and not any(r.approves for r in request.responses):
        _refuse("review", "needs an approve response")
    if "request_changes" not in by_id or not by_id["request_changes"].takes_text:
        _refuse("review", "needs a `request_changes` response that takes text")


_CHECKS = {
    "info": _check_info,
    "question": _check_question,
    "decide": _check_decide,
    "review": _check_review,
}


def check_template(request: NoteRaiseRequested) -> None:
    """Raise `InvalidNoteTemplate` naming the template and the missing part.

    An owner's Note (no kind) is not checked.
    """
    if request.kind is not None:
        _CHECKS[request.kind](request)
