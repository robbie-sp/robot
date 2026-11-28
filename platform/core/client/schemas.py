from datetime import datetime  # noqa: TC003 (pydantic evaluates field types)
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, JsonValue

from core.inbox import Kind, NoteResponse  # noqa: TC001
from core.sources import ItemKind, TrustLevel  # noqa: TC001
from core.work import StepKind  # noqa: TC001


class Out(BaseModel):
    """Base of every response model built from a State row."""

    model_config = ConfigDict(from_attributes=True)


class ConfigOut(Out):
    """What the client needs of the configuration."""

    repos: list[str]


class HealthOut(BaseModel):
    """Core's health: the subscribers that stopped, each with its error."""

    stopped: dict[str, str]


class NoteAnswerOut(Out):
    """How the owner answered a Note."""

    response: str
    text: str | None


class NoteOut(Out):
    """A Note."""

    id: int
    app: str
    kind: Kind | None
    priority: Literal["high", "normal", "low"]
    raised_by: str
    title: str
    body_md: str
    provenance: dict[str, str]
    responses: list[NoteResponse]
    project_id: int | None
    task_id: int | None
    request_id: int | None
    state: Literal["open", "answered", "cleared"]
    answer: NoteAnswerOut | None
    target_repo: str | None
    target_project_id: int | None
    link: str | None


class SessionOut(Out):
    """A Session."""

    id: int
    step_id: int
    mode: str
    state: Literal["running", "ended", "failed", "interrupted"]
    started_at: datetime
    ended_at: datetime | None
    outcome: dict[str, JsonValue] | None
    error: str | None
    tokens: int | None
    cost_usd: float | None


class StepOut(Out):
    """A Step with its Sessions."""

    id: int
    project_id: int
    task_id: int | None
    kind: StepKind
    state: str
    input: dict[str, JsonValue]
    result: dict[str, JsonValue] | None
    sessions: list[SessionOut]


class TaskOut(Out):
    """A Task, with the kind and state of its latest Step."""

    id: int
    project_id: int
    app: str
    task_type: str
    position: int
    title: str
    description: str
    state: str
    blocked_on: str | None
    blocked_reason: str | None
    branch: str | None
    pr_number: int | None
    pr_url: str | None
    current_step_kind: StepKind | None = None
    current_step_state: str | None = None


class ProjectOut(Out):
    """A Project."""

    id: int
    app: str
    slug: str
    title: str
    goal: str
    repo: str
    base_branch: str
    state: str
    last_activity_at: datetime


class ProjectDetailOut(ProjectOut):
    """A Project with its ordered Tasks and its plan Steps."""

    tasks: list[TaskOut]
    plan_steps: list[StepOut]


class RequestOut(Out):
    """A Request, with the Fact that made it."""

    id: int
    type: str
    principal: str
    gate: str | None
    state: str
    note_id: int | None
    at: datetime
    payload: dict[str, Any]


class ItemOut(Out):
    """An item that arrived about the Task."""

    id: int
    channel: str
    external_id: str
    originator: str
    verified: bool
    trust_level: TrustLevel
    kind: ItemKind
    body: str
    url: str
    path: str | None
    line: int | None
    handled: bool


class FactOut(Out):
    """A Fact of the Task's history."""

    id: int
    type: str
    at: datetime
    principal: str
    step_id: int | None
    request_id: int | None
    payload: dict[str, Any]


class TaskDetailOut(TaskOut):
    """A Task with its Steps, Requests, items, Notes and Facts."""

    steps: list[StepOut]
    requests: list[RequestOut]
    items: list[ItemOut]
    notes: list[NoteOut]
    facts: list[FactOut]


class SessionLogEntry(BaseModel):
    """One condensed line of a Session's log."""

    kind: Literal["text", "tool_call", "tool_result", "error"]
    text: str
    tool: str | None


class RaiseNoteIn(BaseModel):
    """The owner raises a Note: for a new Project (`repo`) or about one."""

    text: str
    repo: str | None = None
    project_id: int | None = None


class AnswerNoteIn(BaseModel):
    """The owner answers a Note."""

    response: str
    text: str | None = None


class AbandonIn(BaseModel):
    """The owner abandons a Task or Project, optionally saying why."""

    reason: str | None = None
