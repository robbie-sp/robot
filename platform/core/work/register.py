from typing import TYPE_CHECKING

from core.work.handlers import (
    accept_task_plan,
    block_task,
    change_project_plan,
    complete_project,
    complete_task,
    create_project,
    make_abandon_project_handler,
    make_abandon_task_handler,
    start_step,
    unblock_task,
)
from core.work.plan_change import ProjectPlanChangeRequested
from core.work.projects.facts import (
    ProjectAbandonRequested,
    ProjectCompleteRequested,
    ProjectCreateRequested,
)
from core.work.steps.facts import StepStartRequested
from core.work.tasks.facts import (
    TaskAbandonRequested,
    TaskBlockRequested,
    TaskCompleteRequested,
    TaskPlanAcceptRequested,
    TaskUnblockRequested,
)

if TYPE_CHECKING:
    from core.route import Router
    from core.work.handlers import GitHubCloser


def register(router: Router, github: GitHubCloser) -> None:
    """Register work's handlers; `github` closes PRs of abandoned Tasks."""
    router.register(ProjectCreateRequested, create_project)
    router.register(StepStartRequested, start_step)
    router.register(ProjectPlanChangeRequested, change_project_plan)
    router.register(TaskPlanAcceptRequested, accept_task_plan)
    router.register(TaskBlockRequested, block_task)
    router.register(TaskUnblockRequested, unblock_task)
    router.register(TaskAbandonRequested, make_abandon_task_handler(github))
    router.register(TaskCompleteRequested, complete_task)
    router.register(ProjectAbandonRequested, make_abandon_project_handler(github))
    router.register(ProjectCompleteRequested, complete_project)
