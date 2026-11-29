import os
from uuid import uuid4

import pytest
from sqlalchemy import select
from work_support import MANAGER, add_tasks, append_fact, create_project

from core.config import Config
from core.policy import AutonomyRow
from core.wiring import build_core
from core.work import SessionStarted, StepRow, StepStartRequested

REPO = "robbie-sp/robot"


@pytest.fixture(autouse=True)
def _hermetic_robot_env(monkeypatch):
    """Strip inherited ROBOT_* variables (set when run inside a Session)."""
    for name in [n for n in os.environ if n.startswith("ROBOT_")]:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def core(tmp_path, fake_github):
    runtime = tmp_path / "runtime"
    config = Config(
        runtime_dir=runtime,
        apps={"development": {"repos": [REPO]}},
        checkout_dir=tmp_path / "checkout",
    )
    core = build_core(config, github=fake_github.tool(runtime))
    yield core
    core.services.engine.dispose()


@pytest.fixture
def dev_state(core):
    """A Project with one Task that has a plan Step and a running Session."""
    router = core.services.router
    with core.services.transaction() as db:
        db.query(AutonomyRow).filter_by(
            app="development", gate="change_project_plan"
        ).one().level = "act_silently"
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        router.submit(
            db,
            StepStartRequested(
                kind="plan", project_id=project_id, task_id=task_id, input={}
            ),
            MANAGER.model_copy(update={"project_id": project_id, "task_id": task_id}),
        )
        step_id = db.scalars(select(StepRow.id).order_by(StepRow.id.desc())).first()
        append_fact(
            db,
            SessionStarted(step_id=step_id, run_id=uuid4().hex),
            project_id,
            task_id,
            step_id,
        )
    return {"project_id": project_id, "task_id": task_id, "step_id": step_id}
