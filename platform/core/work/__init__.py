"""work: Projects, Tasks, Steps and Sessions.

Entity ids come from the Fact that creates the entity, so no id is known before
its insert and no counter exists:

- a Project's id is the id of its `ProjectCreateRequested` Fact, and a Step's the
  id of its `StepStartRequested` Fact;
- a Task's id is the id of its `TaskCreated` Fact and a Session's the id of its
  `SessionStarted` Fact. Neither Fact carries the id in its payload (the id is
  its own Fact id), and neither Fact's context can name its own Task. A Session's
  artifacts are keyed by the `run_id` in its `SessionStarted` instead.

Positions number all of a Project's Tasks, abandoned and done ones included.
They are dense from 1 with the closing Task, if any, last: `TaskCreated` shifts
later Tasks up and `TaskMoved` renumbers.

Importing this package registers the projectors of every work Fact.
"""

import core.work.projects.projectors
import core.work.steps.projectors
import core.work.tasks.projectors  # noqa: F401
from core.work.handlers import (
    ClosingTaskExists,
    ClosingTaskWithoutProject,
    PlanChangeInvalid,
    ProjectNotActive,
    ProjectReviseInvalid,
    StepKindInvalid,
    StepNotDone,
    TaskNotBlocked,
    TaskNotOpen,
    TaskTypeInvalid,
    TaskWithoutProject,
)
from core.work.plan_change import (
    AbandonOp,
    CreateOp,
    EditOp,
    MoveOp,
    PlanChange,
    PlanOp,
    ProjectPlanChangeRequested,
    ProjectRevision,
    plan_change_errors,
)
from core.work.projects.facts import (
    ProjectAbandoned,
    ProjectAbandonRequested,
    ProjectCompleted,
    ProjectCompleteRequested,
    ProjectCreated,
    ProjectCreateRequested,
    ProjectPaused,
    ProjectPauseRequested,
    ProjectPlanChanged,
    ProjectRanked,
    ProjectRankRequested,
    ProjectReopened,
    ProjectRevised,
    ProjectReviseRequested,
    ProjectUnpaused,
    ProjectUnpauseRequested,
)
from core.work.projects.models import (
    ProjectRow,
    active_project_app,
    noteable_project_app,
)
from core.work.register import register
from core.work.sequencer import (
    SEQUENCER_PRINCIPAL,
    Advance,
    AdvanceInvalid,
    Judgement,
    Rerun,
    SequencedManager,
    Sequencer,
    Settled,
    first_step,
)
from core.work.sessions.facts import (
    SessionEnded,
    SessionFailed,
    SessionInterrupted,
    SessionStarted,
)
from core.work.sessions.models import SessionRow
from core.work.sessions.priority import owner_initiated, split
from core.work.steps.facts import (
    StepAccepted,
    StepAcceptRequested,
    StepActivated,
    StepCreated,
    StepDone,
    StepFailed,
    StepInterrupted,
    StepStartRequested,
)
from core.work.steps.models import StepRow
from core.work.tasks.facts import (
    TaskAbandoned,
    TaskAbandonRequested,
    TaskActivated,
    TaskBlocked,
    TaskBlockRequested,
    TaskCompleted,
    TaskCompleteRequested,
    TaskCreated,
    TaskCreateRequested,
    TaskEdited,
    TaskMoved,
    TaskUnblocked,
    TaskUnblockRequested,
)
from core.work.tasks.models import TaskRow

__all__ = [
    "SEQUENCER_PRINCIPAL",
    "AbandonOp",
    "Advance",
    "AdvanceInvalid",
    "ClosingTaskExists",
    "ClosingTaskWithoutProject",
    "CreateOp",
    "EditOp",
    "Judgement",
    "MoveOp",
    "PlanChange",
    "PlanChangeInvalid",
    "PlanOp",
    "ProjectAbandonRequested",
    "ProjectAbandoned",
    "ProjectCompleteRequested",
    "ProjectCompleted",
    "ProjectCreateRequested",
    "ProjectCreated",
    "ProjectNotActive",
    "ProjectPauseRequested",
    "ProjectPaused",
    "ProjectPlanChangeRequested",
    "ProjectPlanChanged",
    "ProjectRankRequested",
    "ProjectRanked",
    "ProjectReopened",
    "ProjectReviseInvalid",
    "ProjectReviseRequested",
    "ProjectRevised",
    "ProjectRevision",
    "ProjectRow",
    "ProjectUnpauseRequested",
    "ProjectUnpaused",
    "Rerun",
    "SequencedManager",
    "Sequencer",
    "SessionEnded",
    "SessionFailed",
    "SessionInterrupted",
    "SessionRow",
    "SessionStarted",
    "Settled",
    "StepAcceptRequested",
    "StepAccepted",
    "StepActivated",
    "StepCreated",
    "StepDone",
    "StepFailed",
    "StepInterrupted",
    "StepKindInvalid",
    "StepNotDone",
    "StepRow",
    "StepStartRequested",
    "TaskAbandonRequested",
    "TaskAbandoned",
    "TaskActivated",
    "TaskBlockRequested",
    "TaskBlocked",
    "TaskCompleteRequested",
    "TaskCompleted",
    "TaskCreateRequested",
    "TaskCreated",
    "TaskEdited",
    "TaskMoved",
    "TaskNotBlocked",
    "TaskNotOpen",
    "TaskRow",
    "TaskTypeInvalid",
    "TaskUnblockRequested",
    "TaskUnblocked",
    "TaskWithoutProject",
    "active_project_app",
    "first_step",
    "noteable_project_app",
    "owner_initiated",
    "plan_change_errors",
    "register",
    "split",
]
