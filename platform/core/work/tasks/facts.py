from typing import Literal

from core.history import FactPayload
from core.route import Request


class TaskPlanAcceptRequested(Request):
    """Ask to accept a Task's plan, as written in its design section."""

    task_id: int
    step_id: int
    commit_sha: str
    section_md: str
    summary: str

    def gate(self) -> str:
        """Return the gate this Request is held at."""
        return "accept_task_plan"


class TaskBlockRequested(Request):
    """Block a Task on the owner or on the world."""

    task_id: int
    blocked_on: Literal["owner", "world"]
    reason: str


class TaskUnblockRequested(Request):
    """Unblock a blocked Task."""

    task_id: int


class TaskAbandonRequested(Request):
    """Abandon a Task, closing its open PR."""

    task_id: int
    reason: str


class TaskCompleteRequested(Request):
    """Complete a Task whose PR merged."""

    task_id: int
    pr_number: int
    touched_core: bool


class TaskCreated(FactPayload):
    """A Task was created; its id is this Fact's id, so the payload omits it."""

    project_id: int
    task_type: Literal["build", "cleanup"]
    title: str
    description: str
    position: int


class TaskEdited(FactPayload):
    """A Task's title and description were set."""

    task_id: int
    title: str
    description: str


class TaskMoved(FactPayload):
    """A Task moved to just after another, or to the first position."""

    task_id: int
    after_task_id: int | None


class TaskAbandoned(FactPayload):
    """A Task was abandoned by `by`."""

    task_id: int
    reason: str
    by: str


class TaskActivated(FactPayload):
    """A Task started, on its own branch."""

    task_id: int
    branch: str


class TaskBlocked(FactPayload):
    """A Task was blocked."""

    task_id: int
    blocked_on: Literal["owner", "world"]
    reason: str


class TaskUnblocked(FactPayload):
    """A Task was unblocked."""

    task_id: int


class TaskPlanAccepted(FactPayload):
    """A Task's plan was accepted at this commit."""

    task_id: int
    commit_sha: str


class TaskPrRecorded(FactPayload):
    """The Task's pull request was opened."""

    task_id: int
    pr_number: int
    pr_url: str


class TaskCompleted(FactPayload):
    """The Task's pull request merged."""

    task_id: int
    pr_number: int
    touched_core: bool
