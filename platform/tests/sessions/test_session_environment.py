import json
import os
import pwd
import sys

from work_support import create_project, start_step

from core.config import Config
from core.work import StepRow
from core.work.sessions.environment import session_environment

WRITE_ENVIRONMENT = (
    "import json, os, pathlib, sys; "
    "pathlib.Path(sys.argv[1]).write_text(json.dumps(dict(os.environ)))"
)


async def test_both_session_processes_get_only_the_built_environment(
    runner_env, monkeypatch
):
    tmp_path = runner_env.tmp_path
    monkeypatch.setenv("VIRTUAL_ENV", "/opt/core/.venv")
    monkeypatch.setenv("PATH", f"/opt/core/.venv/bin{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("CORE_MARKER", "1")
    monkeypatch.setenv("HOME", str(tmp_path))
    config = runner_env.services.config
    config.session_env = {"EXTRA": "x", "SHELL": "/bin/owner", "ECHO_APP": "config"}
    setup_file, pi_file = tmp_path / "setup-env.json", tmp_path / "pi-env.json"
    write = [sys.executable, "-c", WRITE_ENVIRONMENT]
    runner_env.app.setup = [*write, str(setup_file)]
    config.pi_command = [*write, str(pi_file)]
    with runner_env.services.transaction() as db:
        project_id = create_project(db, runner_env.services.router)
        step_id = start_step(db, runner_env.services.router, project_id)

    # This pi writes its environment and exits without settling.
    await runner_env.run_until(
        lambda db: db.get_one(StepRow, step_id).state == "failed"
    )

    user = pwd.getpwuid(os.getuid())
    home = user.pw_dir
    for path in (setup_file, pi_file):
        seen = json.loads(path.read_text())
        assert {k: v for k, v in seen.items() if not k.startswith("ROBOT_")} == {
            "HOME": home,
            "USER": user.pw_name,
            "LOGNAME": user.pw_name,
            "SHELL": "/bin/owner",
            "PATH": (
                f"{home}/.local/bin:{home}/.npm-global/bin:/usr/local/bin:/usr/bin:/bin"
            ),
            "LANG": "C.UTF-8",
            "EXTRA": "x",
            "ECHO_APP": "1",
        }, path.name
        assert {k for k in seen if k.startswith("ROBOT_")} == {
            "ROBOT_OUTCOME_PATH",
            "ROBOT_TASK_ID",
            "ROBOT_STEP_ID",
            "ROBOT_STEP_KIND",
            "ROBOT_SESSION_ID",
        }, path.name


def test_session_env_values_are_used_as_written():
    config = Config(session_env={"PATH": "~/bin:$PATH"})

    assert session_environment(config, {})["PATH"] == "~/bin:$PATH"
