import pytest
from github_support import open_pr
from work_support import add_tasks, append_fact, create_project, start_step

from core import sources, work
from core.db import transaction
from core.policy import Policy
from core.route import Router
from core.work import TaskPrRecorded

REPO = "robbie-sp/robot"


@pytest.fixture
def tool(tmp_path, fake_github):
    fake_github.create_repo(REPO, {"README.md": "hello\n"})
    return fake_github.tool(tmp_path / "runtime")


@pytest.fixture
def router(tool):
    router = Router(Policy())
    work.register(router, tool)
    sources.register(router, tool)
    return router


@pytest.fixture
def pr_task(engine, router, tool, fake_github, tmp_path):
    """An active Task with an open PR; returns (project_id, task_id, pr number)."""
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        start_step(db, router, project_id, task_id=task_id)
        number = open_pr(
            fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", {"x.txt": "x"}
        )
        append_fact(
            db,
            TaskPrRecorded(task_id=task_id, pr_number=number, pr_url="u"),
            project_id,
            task_id,
        )
    return project_id, task_id, number
