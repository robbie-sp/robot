from typing import Literal

from pydantic import BaseModel, Field

from core.history import FactPayload
from core.route import Request

type Kind = Literal["decide", "review", "steer", "authorise", "do", "info"]


class NoteResponse(BaseModel):
    """One response a Note accepts; `takes_text` means the answer needs text."""

    id: str
    label: str
    takes_text: bool = False


class NoteRaiseRequested(Request):
    """Raise a Note: a Manager's, or the owner's own (kind None, one target)."""

    kind: Kind | None
    title: str
    body_md: str
    responses: list[NoteResponse] = Field(default_factory=list)
    priority: Literal["high", "normal", "low"] = "normal"
    provenance: dict[str, str] = Field(default_factory=dict)
    project_id: int | None = None
    task_id: int | None = None
    request_id: int | None = None
    target_repo: str | None = None
    target_project_id: int | None = None


class NoteAnswerRequested(Request):
    """The owner answers an open Note with one of its responses."""

    note_id: int
    response: str
    text: str | None = None


class NoteClearRequested(Request):
    """The Manager clears a Note, optionally linking to what it started."""

    note_id: int
    reason: str
    link: str | None = None


class NoteRaised(FactPayload):
    """A Note was raised; `note_id` is the id of its NoteRaiseRequested Fact."""

    note_id: int
    raised_by: str
    app: str
    kind: Kind | None
    title: str
    body_md: str
    responses: list[NoteResponse]
    priority: str
    provenance: dict[str, str]
    project_id: int | None
    task_id: int | None
    request_id: int | None
    target_repo: str | None
    target_project_id: int | None


class NoteAnswered(FactPayload):
    """The owner answered a Note."""

    note_id: int
    response: str
    text: str | None


class NoteCleared(FactPayload):
    """A Note was cleared."""

    note_id: int
    reason: str
    link: str | None
