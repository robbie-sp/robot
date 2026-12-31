from datetime import datetime  # noqa: TC003 (pydantic evaluates field types)
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, JsonValue, PositiveInt

from core.inbox import Envelope, Kind, NoteResponse  # noqa: TC001
from core.policy import TrustLevel  # noqa: TC001
from core.registry import Detail, NoteField  # noqa: TC001


class Out(BaseModel):
    """Base of every response model built from a State row."""

    model_config = ConfigDict(from_attributes=True)


class AppOut(BaseModel):
    """An installed app: the fields of an owner Note raised to it, and its task types.

    `front_door` marks the app that receives owner Notes not about a Project, and
    `tasks_need_project` an app that refuses a Task with no Project.
    """

    name: str
    note_fields: list[NoteField]
    front_door: bool
    task_types: list[str]
    tasks_need_project: bool


class RepositoryOut(BaseModel):
    """The repository that holds Core and the ref its files are read at."""

    url: str
    ref: str


class StoppedOut(BaseModel):
    """A stopped subscriber: the error it raised on Fact `fact_id`."""

    error: str
    fact_id: int


class SweepHealthOut(BaseModel):
    """How the sweeps have gone since Core started.

    `failing_since` is the first failed sweep since the last ok one, if failing.
    """

    last_ok_at: datetime | None
    last_error: str | None
    last_error_at: datetime | None
    failing_since: datetime | None


class SweepOut(BaseModel):
    """What a manual sweep found: the new items and the reads that failed."""

    new_items: int
    errors: list[str]


class RunningSessionOut(Out):
    """A Session still running, and since when."""

    id: int
    step_id: int
    started_at: datetime


class QueuedStepOut(Out):
    """A Step that could start but for the Session limit, or a draining restart."""

    step_id: int
    app: str
    kind: str
    project_id: int | None
    task_id: int | None
    owner_initiated: bool


class HealthOut(BaseModel):
    """Core's health: stopped subscribers, the sweeps, and the Sessions.

    `max_sessions` is the Session limit; `queued` lists the Steps waiting behind
    it, in the order they will start. `draining` is true while a restart waits
    for running Sessions to finish.
    """

    stopped: dict[str, StoppedOut]
    sweep: SweepHealthOut
    sessions: list[RunningSessionOut]
    max_sessions: int
    queued: list[QueuedStepOut]
    draining: bool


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
    target_project_id: int | None
    link: str | None
    why: str | None
    exact_action: str | None
    envelope: Envelope | None
    project_title: str | None
    task_title: str | None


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
    project_id: int | None
    task_id: int | None
    kind: str
    state: str
    input: dict[str, JsonValue]
    result: dict[str, JsonValue] | None
    sessions: list[SessionOut]


class TaskOut(Out):
    """A Task, with the kind and state of its latest Step."""

    id: int
    project_id: int | None
    app: str
    task_type: str
    position: int | None
    title: str
    description: str
    state: str
    blocked_on: str | None
    blocked_reason: str | None
    details: list[Detail] = []
    current_step_kind: str | None = None
    current_step_state: str | None = None


class ProjectOut(Out):
    """A Project; `rank` is None unless it is active, and only then can it be paused."""

    id: int
    app: str
    title: str
    goal: str
    state: str
    rank: int | None
    paused: bool
    last_activity_at: datetime
    details: list[Detail] = []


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
    kind: str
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
    """The owner raises a Note: about a Project, or with the front door's `subject`."""

    text: str
    project_id: int | None = None
    subject: dict[str, JsonValue] = {}


class CreateTaskIn(BaseModel):
    """The owner creates a Task of one of `app`'s task types.

    The Task belongs to `project_id`, an active Project of `app`, or to no Project.
    """

    app: str
    task_type: str
    title: str
    description: str = ""
    project_id: int | None = None


class AnswerNoteIn(BaseModel):
    """The owner answers a Note."""

    response: str
    text: str | None = None


class SkipIn(BaseModel):
    """The owner skips the Fact a subscriber stopped on."""

    fact_id: int


class ProjectReviseIn(BaseModel):
    """The owner changes a Project's title and goal; a missing field is kept."""

    title: str | None = None
    goal: str | None = None


class ProjectRankIn(BaseModel):
    """The owner moves a Project to this place in the ranking, 1 being the highest."""

    rank: PositiveInt


class AbandonIn(BaseModel):
    """The owner abandons a Task or Project, optionally saying why."""

    reason: str | None = None
