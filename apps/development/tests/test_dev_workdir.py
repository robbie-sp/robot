import pytest
from github_support import git

from core.db import writing_as
from core.work.sessions.app import WorkdirFailed
from development.models import DevProjectRow, DevTaskRow


@pytest.mark.real_git
def test_task_step_works_on_its_task_branch(dev):
    task_id = dev.task_executing()
    step = dev.latest_step(task_id)

    workdir = dev.services.apps["development"].runtime.sessions.prepare_workdir(
        dev.services, step.id
    )

    assert workdir == dev.services.config.runtime_dir / "worktrees" / str(task_id)
    branch = dev.get(DevTaskRow, task_id).branch
    assert git(workdir, "rev-parse", "--abbrev-ref", "HEAD") == branch
    assert (workdir / "README.md").read_text() == "hello\n"


@pytest.mark.real_git
def test_project_step_works_detached_at_the_base(dev):
    project_id = dev.new_project()
    step = dev.latest_project_step(project_id)

    workdir = dev.services.apps["development"].runtime.sessions.prepare_workdir(
        dev.services, step.id
    )

    runtime = dev.services.config.runtime_dir
    assert workdir == runtime / "worktrees" / f"project-{project_id}"
    assert git(workdir, "rev-parse", "--abbrev-ref", "HEAD") == "HEAD"
    assert (workdir / "README.md").exists()


@pytest.mark.real_git
def test_github_failure_is_workdir_failed(dev):
    project_id = dev.new_project()
    step = dev.latest_project_step(project_id)
    with dev.tx() as db, writing_as(db, "development"):
        db.get_one(DevProjectRow, project_id).repo = "nobody/gone"

    with pytest.raises(WorkdirFailed, match="nobody/gone"):
        dev.services.apps["development"].runtime.sessions.prepare_workdir(
            dev.services, step.id
        )
