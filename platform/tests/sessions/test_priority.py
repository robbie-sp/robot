from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

from sqlalchemy import select
from work_support import (
    ECHO,
    MANAGER,
    OWNER,
    create_project,
    create_projectless_task,
    create_task,
    start_step,
)

from core.work import (
    ProjectAbandonRequested,
    ProjectCompleteRequested,
    ProjectCreateRequested,
    ProjectPauseRequested,
    ProjectRankRequested,
    ProjectRow,
    ProjectUnpauseRequested,
    StepRow,
    StepStartRequested,
    TaskCreateRequested,
    TaskRow,
    split,
)
from core.work.sessions.priority import ordered, owner_initiated

if TYPE_CHECKING:
    from core.registry import InstalledApp


def last_step(db):
    newest = db.scalars(select(StepRow.id).order_by(StepRow.id.desc())).first()
    return db.get_one(StepRow, newest)


def owner_task_step(db, router, app="echo"):
    """Start a Step of a Task the owner created; return the Step."""
    router.submit(
        db,
        TaskCreateRequested(
            project_id=None, task_type="chore", title="Owner's", description="x."
        ),
        OWNER.model_copy(update={"app": app}),
    )
    task_id = db.scalars(select(TaskRow.id).order_by(TaskRow.id.desc())).first()
    return start_task_step(db, router, task_id)


def test_owner_step_outranks_an_older_background_step(echo_runner_env):
    router = echo_runner_env.services.router
    with echo_runner_env.services.transaction() as db:
        background = start_task_step(db, router, create_projectless_task(db, router))
        owned = owner_task_step(db, router)
        assert owned.id > background.id
        assert [owner_initiated(db, s) for s in (background, owned)] == [False, True]
        assert [s.id for s in ordered(db, [background, owned])] == [
            owned.id,
            background.id,
        ]


def test_equal_class_orders_by_id(runner_env):
    router = runner_env.services.router
    with runner_env.services.transaction() as db:
        projects = [create_project(db, router, slug=s) for s in "abc"]
        ids = [start_step(db, router, p) for p in projects]
        startable, queued = split(db, {}, 2, draining=False)
        assert [s.id for s in startable] == ids[:2]
        assert [s.id for s in queued] == ids[2:]


def test_the_highest_ranked_project_starts_first(runner_env):
    router = runner_env.services.router
    with runner_env.services.transaction() as db:
        a, b, c = (create_project(db, router, slug=s) for s in "abc")
        steps = {p: start_step(db, router, p) for p in (a, b, c)}
        router.submit(db, ProjectRankRequested(project_id=c, rank=1), OWNER)
        startable, queued = split(db, {}, 1, draining=False)
        assert [s.id for s in startable] == [steps[c]]
        assert [s.id for s in queued] == [steps[a], steps[b]]


def test_rank_outranks_an_owner_created_task(runner_env):
    router = runner_env.services.router
    with runner_env.services.transaction() as db:
        top, low = (create_project(db, router, slug=s) for s in ("top", "low"))
        router.submit(
            db,
            TaskCreateRequested(
                project_id=low, task_type="build", title="Mine", description="x."
            ),
            OWNER.model_copy(update={"project_id": low}),
        )
        task_id = db.scalars(select(TaskRow.id).order_by(TaskRow.id.desc())).first()
        owned = start_step(db, router, low, task_id, kind="execute")
        background = start_step(db, router, top)
        assert owner_initiated(db, db.get_one(StepRow, owned))
        assert [s.id for s in split(db, {}, 2, draining=False)[0]] == [
            background,
            owned,
        ]


def test_a_paused_project_starts_and_queues_nothing_until_unpaused(runner_env):
    router = runner_env.services.router
    runner_env.services.config.max_sessions = 1
    runner = runner_env.runner
    with runner_env.services.transaction() as db:
        top, low = (create_project(db, router, slug=s) for s in ("top", "low"))
        top_step, low_step = (start_step(db, router, p) for p in (top, low))
        router.submit(db, ProjectPauseRequested(project_id=top), OWNER)
        assert [s.id for s in runner.startable(db)] == [low_step]
        assert runner.queued(db) == []
        router.submit(db, ProjectUnpauseRequested(project_id=top), OWNER)
        assert [s.id for s in runner.startable(db)] == [top_step]
        assert [s.id for s in runner.queued(db)] == [low_step]


def test_a_step_does_not_start_if_its_project_was_paused_meanwhile(runner_env):
    """The runner checks again once the workdir is ready."""
    router = runner_env.services.router
    with runner_env.services.transaction() as db:
        project_id = create_project(db, router)
        step = db.get_one(StepRow, start_step(db, router, project_id))
        assert runner_env.runner._still_startable(db, step)
        router.submit(db, ProjectPauseRequested(project_id=project_id), OWNER)
        assert not runner_env.runner._still_startable(db, step)


def test_a_step_of_no_ranked_project_starts_first(runner_env):
    router = runner_env.services.router
    with runner_env.services.transaction() as db:
        active, done = (create_project(db, router, slug=s) for s in ("a", "b"))
        ranked = start_step(db, router, active)
        finish_project(db, router, done)
        unranked = start_step(db, router, done)
        assert [s.id for s in split(db, {}, 2, draining=False)[0]] == [unranked, ranked]


def test_a_task_with_no_project_starts_before_a_ranked_project(echo_runner_env):
    router = echo_runner_env.services.router
    with echo_runner_env.services.transaction() as db:
        router.submit(
            db,
            ProjectCreateRequested(title="E", goal="e", subject={}, owner_note_id=None),
            ECHO,
        )
        project_id = db.scalars(select(ProjectRow.id)).one()
        router.submit(
            db,
            TaskCreateRequested(
                project_id=project_id, task_type="chore", title="In", description="x."
            ),
            ECHO.model_copy(update={"project_id": project_id}),
        )
        task_id = db.scalars(select(TaskRow.id)).one()
        router.submit(
            db,
            StepStartRequested(
                kind="work", project_id=project_id, task_id=task_id, input={}
            ),
            ECHO,
        )
        ranked = last_step(db)
        projectless = start_task_step(db, router, create_projectless_task(db, router))
        assert [s.id for s in split(db, {}, 2, draining=False)[0]] == [
            projectless.id,
            ranked.id,
        ]


def test_saturated_limit_starts_the_owner_step_and_queues_the_rest(echo_runner_env):
    router = echo_runner_env.services.router
    runner = echo_runner_env.runner
    echo_runner_env.services.config.max_sessions = 1
    with echo_runner_env.services.transaction() as db:
        background = start_task_step(db, router, create_projectless_task(db, router))
        owned = owner_task_step(db, router)
        assert [s.id for s in runner.startable(db)] == [owned.id]
        assert [s.id for s in runner.queued(db)] == [background.id]


def test_one_project_never_queues_two_steps(runner_env):
    router = runner_env.services.router
    runner_env.services.config.max_sessions = 1
    with runner_env.services.transaction() as db:
        a = create_project(db, router, slug="a")
        first = start_step(db, router, a)
        start_step(db, router, a)
        assert [s.id for s in runner_env.runner.startable(db)] == [first]
        assert runner_env.runner.queued(db) == []


def test_draining_queues_everything(runner_env):
    router = runner_env.services.router
    with runner_env.services.transaction() as db:
        a = create_project(db, router, slug="a")
        first = start_step(db, router, a)
        runner_env.services.restart.draining = True
        assert runner_env.runner.startable(db) == []
        assert [s.id for s in runner_env.runner.queued(db)] == [first]


class Deferring:
    """A runtime that defers the Steps named in `held`."""

    def __init__(self, held):
        self.held = held

    def defers(self, db, step):
        return step.id in self.held


def test_a_deferred_step_takes_no_slot_and_holds_back_no_other(runner_env):
    router = runner_env.services.router
    with runner_env.services.transaction() as db:
        project_id = create_project(db, router)
        task_id = create_task(db, router, project_id, "Build")
        held = start_step(db, router, project_id, task_id, kind="execute")
        later = start_step(db, router, project_id)
        deferring = Deferring({held})
        installed = cast("InstalledApp", SimpleNamespace(runtime=deferring))
        apps = {"development": installed}

        startable, queued = split(db, apps, 1, draining=False)
        assert [s.id for s in startable] == [later]
        assert queued == []

        deferring.held = set()
        startable, queued = split(db, apps, 1, draining=False)
        assert [s.id for s in startable] == [held]
        assert queued == []


def start_task_step(db, router, task_id):
    router.submit(
        db,
        StepStartRequested(kind="work", project_id=None, task_id=task_id, input={}),
        ECHO,
    )
    return last_step(db)


def test_project_step_is_not_owner_initiated(runner_env):
    router = runner_env.services.router
    with runner_env.services.transaction() as db:
        step_id = start_step(db, router, create_project(db, router))
        assert not owner_initiated(db, db.get_one(StepRow, step_id))


def finish_project(db, router, project_id, *, abandon=False):
    request = (
        ProjectAbandonRequested(project_id=project_id, reason="x")
        if abandon
        else ProjectCompleteRequested(project_id=project_id)
    )
    router.submit(db, request, OWNER if abandon else MANAGER)


def test_project_step_may_start_in_a_done_project_but_not_an_abandoned_one(
    runner_env,
):
    router = runner_env.services.router
    runner = runner_env.runner
    with runner_env.services.transaction() as db:
        done = create_project(db, router, slug="done")
        gone = create_project(db, router, slug="gone")
        done_step = start_step(db, router, done)
        gone_step = start_step(db, router, gone)
        finish_project(db, router, done)
        finish_project(db, router, gone, abandon=True)
        assert [s.id for s in runner.startable(db)] == [done_step]
        assert runner._still_startable(db, db.get_one(StepRow, done_step))
        assert not runner._still_startable(db, db.get_one(StepRow, gone_step))


def test_task_step_never_starts_in_a_done_project(runner_env):
    router = runner_env.services.router
    runner = runner_env.runner
    with runner_env.services.transaction() as db:
        project_id = create_project(db, router)
        task_id = create_task(db, router, project_id, "Build")
        step_id = start_step(db, router, project_id, task_id, kind="execute")
        assert runner._still_startable(db, db.get_one(StepRow, step_id))
        finish_project(db, router, project_id)
        assert runner.startable(db) == []
        assert not runner._still_startable(db, db.get_one(StepRow, step_id))
