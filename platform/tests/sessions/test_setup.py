import os
import sys
from pathlib import Path

from core.work.sessions.setup import run_setup


def python(code):
    return [sys.executable, "-c", code]


async def test_setup_runs_in_the_workdir_with_the_env(tmp_path):
    command = python(
        "import os, pathlib; pathlib.Path('ran').write_text(os.environ['MARK'])"
    )
    log = tmp_path / "setup.log"

    error = await run_setup(command, tmp_path, os.environ | {"MARK": "x"}, log, 30)

    assert error is None
    assert (tmp_path / "ran").read_text() == "x"


async def test_a_failing_setup_returns_its_exit_code_and_output(tmp_path):
    command = python("import sys; print('npm ERR! no network'); sys.exit(3)")
    log = tmp_path / "setup.log"

    error = await run_setup(command, tmp_path, dict(os.environ), log, 30)

    assert error is not None
    assert "exited with code 3" in error
    assert "npm ERR! no network" in error
    assert "npm ERR! no network" in log.read_text()


async def test_a_failing_setup_reports_only_the_end_of_long_output(tmp_path):
    command = python("import sys; print('x' * 10000); print('the cause'); sys.exit(1)")

    error = await run_setup(
        command, tmp_path, dict(os.environ), tmp_path / "setup.log", 30
    )

    assert error is not None
    assert "the cause" in error
    assert len(error) < 3000


async def test_a_setup_that_overruns_is_killed_with_its_children(tmp_path):
    child = tmp_path / "child.pid"
    command = python(
        "import subprocess, sys, time, pathlib\n"
        "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        f"pathlib.Path({str(child)!r}).write_text(str(p.pid))\n"
        "time.sleep(60)"
    )

    error = await run_setup(
        command, tmp_path, dict(os.environ), tmp_path / "setup.log", 1
    )

    assert error is not None
    assert "timed out after 1s" in error
    pid = int(child.read_text())
    assert not _alive(pid)


async def test_a_setup_that_cannot_start_is_an_error(tmp_path):
    error = await run_setup(
        [str(tmp_path / "missing")],
        tmp_path,
        dict(os.environ),
        tmp_path / "setup.log",
        30,
    )

    assert error is not None
    assert "could not start" in error


def _alive(pid):
    """Whether `pid` runs and is not a zombie."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
    except FileNotFoundError:
        return False
    return stat.split(") ")[1][0] != "Z"
