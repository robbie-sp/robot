from core.history import FactPayload
from core.route import Request


class ProjectCreateRequested(Request):
    """Create a Project; its id is the id of this Fact."""

    repo: str
    base_branch: str
    title: str
    goal: str
    slug: str
    owner_note_id: int | None


class ProjectAbandonRequested(Request):
    """Abandon a Project and every open Task in it."""

    project_id: int
    reason: str


class ProjectCompleteRequested(Request):
    """Complete a Project."""

    project_id: int


class ProjectCreated(FactPayload):
    """A Project was created."""

    project_id: int
    repo: str
    base_branch: str
    title: str
    goal: str
    slug: str


class ProjectRevised(FactPayload):
    """A plan change revised the Project's title and goal."""

    project_id: int
    title: str
    goal: str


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
