from pydantic import JsonValue, PositiveInt  # noqa: TC002

from core.history import FactPayload
from core.route import Request


class ProjectCreateRequested(Request):
    """Create a Project; its id is the id of this Fact.

    `subject` is the app's, uninterpreted by Core: what the Project is about
    (for Development, its repo).
    """

    title: str
    goal: str
    subject: dict[str, JsonValue]
    owner_note_id: int | None


class ProjectAbandonRequested(Request):
    """Abandon a Project and every open Task in it."""

    project_id: int
    reason: str


class ProjectReviseRequested(Request):
    """The owner changes an active Project's title and goal."""

    project_id: int
    title: str
    goal: str


class ProjectRankRequested(Request):
    """The owner moves an active Project to a place in the ranking.

    A rank beyond the last place means the last place.
    """

    project_id: int
    rank: PositiveInt


class ProjectPauseRequested(Request):
    """The owner pauses an active Project: no Step or Task of it starts."""

    project_id: int


class ProjectUnpauseRequested(Request):
    """The owner ends a Project's pause."""

    project_id: int


class ProjectCompleteRequested(Request):
    """Complete a Project."""

    project_id: int


class ProjectCreated(FactPayload):
    """A Project was created; its app's projector reads `subject`."""

    project_id: int
    title: str
    goal: str
    subject: dict[str, JsonValue]


class ProjectRevised(FactPayload):
    """A plan change or the owner revised the Project's title and goal."""

    project_id: int
    title: str
    goal: str


class ProjectRanked(FactPayload):
    """The Project took this rank; those between its old and new places shifted."""

    project_id: int
    rank: int


class ProjectPaused(FactPayload):
    """The owner paused the Project."""

    project_id: int


class ProjectUnpaused(FactPayload):
    """The owner ended the Project's pause."""

    project_id: int


class ProjectReopened(FactPayload):
    """A new Task made a done Project active again."""

    project_id: int


class ProjectPlanChanged(FactPayload):
    """A Project plan Step's change was applied."""

    project_id: int
    step_id: int


class ProjectAbandoned(FactPayload):
    """The Project was abandoned."""

    project_id: int
    reason: str


class ProjectCompleted(FactPayload):
    """The Project was completed."""

    project_id: int
