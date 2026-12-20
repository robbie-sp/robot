from typing import Literal

from pydantic import BaseModel, Field, JsonValue, field_validator

from core.history import FactPayload
from core.route import Request

type Kind = Literal["info", "question", "decide", "review"]

# Kinds an earlier Core wrote, and the template each now reads as.
LEGACY_KINDS = {"steer": "question", "authorise": "decide", "do": "info"}


def _current_kind(kind: object) -> object:
    return LEGACY_KINDS.get(kind, kind) if isinstance(kind, str) else kind


class NoteRequest(BaseModel):
    """A Request a Note response submits as the owner: its type name and payload."""

    type: str
    payload: dict[str, JsonValue]

    @classmethod
    def of(cls, request: Request) -> NoteRequest:
        """Name `request` by its type and carry its payload."""
        return cls(type=type(request).__name__, payload=request.model_dump(mode="json"))


class NoteResponse(BaseModel):
    """One response a Note accepts; `takes_text` means the answer needs text.

    Answering with a response that carries a `request` submits that Request.
    On a Note that holds a Request, a response that `approves` (or has the id
    "approve") approves it, which dispatches it; any other declines it.
    """

    id: str
    label: str
    takes_text: bool = False
    approves: bool = False
    request: NoteRequest | None = None
    starts: str | None = None


class Ref(BaseModel):
    """A named thing a Note is about, with where the client shows it."""

    id: int
    name: str
    url: str


class StepRef(BaseModel):
    """The Step a Note is about."""

    id: int
    kind: str


class NoteLink(BaseModel):
    """A link in a Note's header: a label and where it goes."""

    label: str
    url: str


class Envelope(BaseModel):
    """The header Core builds when a Note is raised, and never changes after.

    No Session or Manager writes it: it is built from rows, the manifest and the
    app's links.
    """

    project: Ref | None
    task: Ref | None
    step: StepRef | None
    stages: list[str]
    stage: str | None
    purpose: str | None
    links: list[NoteLink]


class NoteRaiseRequested(Request):
    """Raise a Note: a Manager's, or the owner's own (kind None).

    An owner Note is about one active Project (`target_project_id`), or else
    carries a `subject` the front-door app checks.
    """

    kind: Kind | None
    title: str
    body_md: str
    responses: list[NoteResponse] = Field(default_factory=list)
    priority: Literal["high", "normal", "low"] = "normal"
    provenance: dict[str, str] = Field(default_factory=dict)
    project_id: int | None = None
    task_id: int | None = None
    request_id: int | None = None
    subject: dict[str, JsonValue] = Field(default_factory=dict)
    target_project_id: int | None = None
    why: str | None = None
    exact_action: str | None = None
    step_id: int | None = None

    _kind = field_validator("kind", mode="before")(_current_kind)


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


class NoteForwardRequested(Request):
    """The Manager of a Note's app hands the owner's Note to another app."""

    note_id: int
    to_app: str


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
    subject: dict[str, JsonValue]
    target_project_id: int | None
    why: str | None = None
    exact_action: str | None = None
    envelope: Envelope | None = None

    _kind = field_validator("kind", mode="before")(_current_kind)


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


class NoteForwarded(FactPayload):
    """A Note was handed from one app to another; its id is unchanged."""

    note_id: int
    from_app: str
    to_app: str
