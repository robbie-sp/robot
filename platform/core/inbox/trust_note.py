"""The Note that holds a Request held for trust: what to build, and what it offers.

Core builds it and the app's Manager raises it (only the owner or a Manager may
raise a Note). Text that came from a Session is quoted whole, never run;
the body of the item that lowered the Session's trust is not repeated.
"""

import json
import re
from typing import TYPE_CHECKING

from sqlalchemy import select

from core.history import FactRow, payload_of
from core.inbox.names import task_name
from core.inbox.notes import NoteRaiseRequested, NoteRequest, NoteResponse
from core.policy import meets, threshold, trust_level
from core.route import Request, RequestHeld
from core.sources.facts import ItemArrived
from core.sources.originators import OriginatorTrustRequested
from core.work.sessions.models import SessionRow
from core.work.tasks.models import TaskRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

APPROVE_ONCE = NoteResponse(
    id="approve_once",
    label="Approve once",
    approves=True,
    starts="runs the held request once",
)
DECLINE = NoteResponse(
    id="decline", label="Decline", starts="refuses it; the Session is told"
)


# Characters that `str.isprintable` accepts and a browser draws as nothing: joiners,
# fillers, blanks and variation selectors.
_DRAWN_AS_NOTHING = re.compile(
    r"[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180d\u180f\u2800\u3164"
    r"\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]"
)


def _visible(line: str) -> str:
    """Show each character the owner could not see, or that reorders text, escaped.

    Half of a surrogate pair is one of them; it could not be stored as it is.
    """
    return "".join(
        char
        if char == "\t" or (char.isprintable() and not _DRAWN_AS_NOTHING.match(char))
        else char.encode("unicode_escape").decode()
        for char in line
    )


def _quoted(text: str) -> str:
    """Return `text` whole and quoted, one line per `>`."""
    return "\n".join(f"> {_visible(line)}" for line in text.splitlines() or [""])


def _asked(request: Request) -> str:
    """Show every field of the Request, whole: approving it runs all of them.

    Texts are quoted, so that none can pass for a line of the Note itself; the client
    draws the lines that start with `> ` apart from the rest.
    """
    parts = [type(request).__name__]
    for name, value in request.model_dump(mode="json").items():
        if name == "source_trust":
            continue
        if isinstance(value, dict | list):
            shown = json.dumps(value, indent=2, ensure_ascii=False)
        elif isinstance(value, str):
            shown = value
        else:
            parts.append(f"{name}: {json.dumps(value)}")
            continue
        parts.append(f"{name}:\n{_quoted(shown)}")
    return "\n\n".join(parts)


def _asked_by(db: Session, row: FactRow) -> str:
    """Say who asked and for which Task, as far as the Request's row says."""
    lines = []
    if row.task_id is not None:
        task = db.get(TaskRow, row.task_id)
        if task is not None:
            lines.append(f"Task: {task_name(task.title, task.id)}")
    lines.append(f"Asked by: {row.principal}")
    return "\n".join(lines)


def _lowering_item(db: Session, row: FactRow) -> FactRow | None:
    """Return the item that last lowered the Session behind the Request, if any."""
    if row.step_id is None:
        return None
    session_id = db.scalars(
        select(SessionRow.id)
        .where(SessionRow.step_id == row.step_id, SessionRow.id < row.id)
        .order_by(SessionRow.id.desc())
    ).first()
    if session_id is None:
        return None
    item_id = db.scalars(
        select(FactRow.payload["item_id"].as_integer())
        .where(
            FactRow.type == "SessionTrustLowered",
            FactRow.payload["session_id"].as_integer() == session_id,
            FactRow.id < row.id,
        )
        .order_by(FactRow.id.desc())
    ).first()
    return None if item_id is None else db.get(FactRow, item_id)


def trust_note(db: Session, held: RequestHeld) -> NoteRaiseRequested:
    """Build the Note for a Request held for trust.

    It offers *Approve once*, *Decline* and, only when it can help, *Approve and
    trust this sender*: the sender's item was verified, the sender is not yet
    listed and the app's threshold is Trusted or lower.
    """
    row = db.get_one(FactRow, held.request_id)
    request = payload_of(row)
    if not isinstance(request, Request):
        msg = f"Fact {row.id} is a {row.type}, not a Request"
        raise TypeError(msg)
    if row.app is None:
        msg = f"Request {row.id} names no app"
        raise ValueError(msg)
    required = threshold(db, row.app, request.reaction_task_type())
    responses = [APPROVE_ONCE]
    item_row = _lowering_item(db, row)
    item = None if item_row is None else payload_of(item_row)
    if isinstance(item, ItemArrived):
        why = (
            f"It rests on material from {item.originator} on {item.channel} "
            f"({'verified' if item.verified else 'unverified'}, "
            f"{item.trust_level}); this app needs {required} or better."
        )
        if (
            item.verified
            and meets("trusted", required)
            and trust_level(db, item.channel, item.originator, verified=True)
            == "unknown"
        ):
            responses.append(
                NoteResponse(
                    id="approve_and_trust",
                    label="Approve and trust this sender",
                    approves=True,
                    starts="runs it and trusts this sender",
                    request=NoteRequest.of(
                        OriginatorTrustRequested(
                            channel=item.channel,
                            originator=item.originator,
                            level="trusted",
                        )
                    ),
                )
            )
    else:
        why = f"This app needs {required} or better."
    provenance = {"request_id": str(row.id)}
    if row.step_id is not None:
        provenance["step_id"] = str(row.step_id)
    return NoteRaiseRequested(
        kind="decide",
        title=f"Held for trust: {type(request).__name__}",
        why=why,
        exact_action=f"{_asked(request)}\n\n{_asked_by(db, row)}",
        body_md="Approving runs the held request exactly as shown under Exact action.",
        responses=[*responses, DECLINE],
        provenance=provenance,
        project_id=row.project_id,
        task_id=row.task_id,
        request_id=row.id,
        step_id=row.step_id,
    )
