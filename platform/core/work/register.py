from typing import TYPE_CHECKING

from core.work.handlers import (
    abandon_project,
    abandon_task,
    accept_step,
    block_task,
    change_project_plan,
    complete_project,
    complete_task,
    create_project,
    make_create_task,
    make_plan_change_check,
    make_step_accept_check,
    make_step_start_check,
    make_task_create_check,
    pause_project,
    rank_project,
    revise_project,
    start_step,
    unblock_task,
    unpause_project,
)
from core.work.plan_change import ProjectPlanChangeRequested
from core.work.projects.facts import (
    ProjectAbandonRequested,
    ProjectCompleteRequested,
    ProjectCreateRequested,
    ProjectPauseRequested,
    ProjectRankRequested,
    ProjectReviseRequested,
    ProjectUnpauseRequested,
)
from core.work.steps.facts import StepAcceptRequested, StepStartRequested
from core.work.tasks.facts import (
    TaskAbandonRequested,
    TaskBlockRequested,
    TaskCompleteRequested,
    TaskCreateRequested,
    TaskUnblockRequested,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from core.registry import InstalledApp
    from core.route import Router


def register(router: Router, apps: Mapping[str, InstalledApp]) -> None:
    """Register work's handlers; Task types, Step kinds and gates come from `apps`."""
    router.register(ProjectCreateRequested, create_project)
    router.register(
        TaskCreateRequested,
        make_create_task(apps),
        validate=make_task_create_check(apps),
    )
    router.register(
        StepStartRequested, start_step, validate=make_step_start_check(apps)
    )
    router.register(
        ProjectPlanChangeRequested,
        change_project_plan,
        validate=make_plan_change_check(apps),
    )
    router.register(
        StepAcceptRequested, accept_step, validate=make_step_accept_check(apps)
    )
    router.register(TaskBlockRequested, block_task)
    router.register(TaskUnblockRequested, unblock_task)
    router.register(TaskAbandonRequested, abandon_task)
    router.register(TaskCompleteRequested, complete_task)
    router.register(ProjectAbandonRequested, abandon_project)
    router.register(ProjectReviseRequested, revise_project)
    router.register(ProjectRankRequested, rank_project)
    router.register(ProjectPauseRequested, pause_project)
    router.register(ProjectUnpauseRequested, unpause_project)
    router.register(ProjectCompleteRequested, complete_project)
