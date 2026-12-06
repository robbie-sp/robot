from typing import Literal

from core.history import FactPayload
from core.route import Request


class TaskCreateRequested(Request):
    """Create a Task of one of its app's `task_types`.

    A `closing` Task stays last in its Project and plan changes leave it alone;
    a Project has at most one. A Task with no Project (`project_id` None) takes its
    app from the Request's context, has no position and is never `closing`.
    """

    project_id: int | None
    task_type: str
    title: str
    description: str
    closing: bool = False

    def reaction_task_type(self) -> str | None:
        """Return the Task type, whose trust threshold may override the app's."""
        return self.task_type


class TaskBlockRequested(Request):
    """Block a Task on the owner, on its app or on the world."""

    task_id: int
    blocked_on: Literal["owner", "app", "world"]
    reason: str


class TaskUnblockRequested(Request):
    """Unblock a blocked Task."""

    task_id: int


class TaskAbandonRequested(Request):
    """Abandon an open Task."""

    task_id: int
    reason: str


class TaskCompleteRequested(Request):
    """Complete a Task."""

    task_id: int


class TaskCreated(FactPayload):
    """A Task was created; its id is this Fact's id, so the payload omits it."""

    project_id: int | None
    task_type: str
    title: str
    description: str
    position: int | None
    closing: bool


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
    """A Task started: its first Step was created."""

    task_id: int


class TaskBlocked(FactPayload):
    """A Task was blocked."""

    task_id: int
    blocked_on: Literal["owner", "app", "world"]
    reason: str


class TaskUnblocked(FactPayload):
    """A Task was unblocked."""

    task_id: int


class TaskCompleted(FactPayload):
    """The Task is done."""

    task_id: int
