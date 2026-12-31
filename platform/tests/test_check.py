"""The check script's parts: what each runs, and that the contracts bite."""

import fcntl
import os
import select
import shutil
import signal
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from checkout_support import write_shim

from core.config import REPO_ROOT

CHECK = REPO_ROOT / "platform" / "check"
PYPROJECT = REPO_ROOT / "pyproject.toml"
LINT_IMPORTS = Path(sys.executable).parent / "lint-imports"
PACKAGES = {
    "core": REPO_ROOT / "platform" / "core",
    "development": REPO_ROOT / "apps" / "development" / "development",
    "noticeboard": REPO_ROOT / "apps" / "noticeboard" / "noticeboard",
}
# Used, so that ruff's unused-import rule would not catch it before the contract.
PROBE = '''"""A throwaway module that breaks the Core-imports-no-app contract."""

import development.app

RUNTIME = development.app.Development
'''


def test_check_script_is_valid_executable_bash():
    result = subprocess.run(
        ["bash", "-n", str(CHECK)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    assert CHECK.stat().st_mode & 0o111


def test_lint_runs_the_import_contracts():
    assert "uv run lint-imports" in CHECK.read_text()


def test_the_contracts_are_the_two_boundaries_the_design_names():
    contracts = tomllib.loads(PYPROJECT.read_text())["tool"]["importlinter"]
    forbidden, independence = contracts["contracts"]
    assert forbidden["type"] == "forbidden"
    assert forbidden["source_modules"] == ["core"]
    assert forbidden["forbidden_modules"] == ["development", "noticeboard"]
    assert independence["type"] == "independence"
    assert independence["modules"] == ["development", "noticeboard"]


def copy_packages(root: Path) -> None:
    """Copy each package into `root`, where it is importable by its own name."""
    for name, source in PACKAGES.items():
        shutil.copytree(
            source, root / name, ignore=shutil.ignore_patterns("__pycache__")
        )


def lint_imports(root: Path) -> subprocess.CompletedProcess[str]:
    """Run the repository's contracts over the packages copied into `root`."""
    return subprocess.run(
        [str(LINT_IMPORTS), "--config", str(PYPROJECT)],
        cwd=root,
        env=os.environ | {"PYTHONPATH": str(root)},
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_contracts_hold_for_the_packages_as_they_are(tmp_path):
    copy_packages(tmp_path)

    result = lint_imports(tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "0 broken" in result.stdout


def test_core_importing_an_app_breaks_the_contract_by_name(tmp_path):
    copy_packages(tmp_path)
    (tmp_path / "core" / "boundary_probe.py").write_text(PROBE)

    result = lint_imports(tmp_path)

    assert result.returncode != 0
    assert "Core does not import an app BROKEN" in result.stdout
    assert "core.boundary_probe -> development.app" in result.stdout


def test_an_app_importing_another_breaks_the_contract_by_name(tmp_path):
    copy_packages(tmp_path)
    (tmp_path / "noticeboard" / "boundary_probe.py").write_text(PROBE)

    result = lint_imports(tmp_path)

    assert result.returncode != 0
    assert "Apps do not import each other BROKEN" in result.stdout


# `uv run <tool> ...` and `npm ... run <script> ...`: the exit code comes from
# SHIM_EXIT_<tool or script>, else SHIM_EXIT.
DEEP_SHIM = """
echo "$(basename "$0") $*" >> "$SHIM_LOG"
if [ "$(basename "$0")" = npm ]; then
    per_tool="SHIM_EXIT_${5#deep:}"
else
    per_tool="SHIM_EXIT_$2"
fi
exit "${!per_tool:-${SHIM_EXIT:-0}}"
"""


def deep(tmp_path, monkeypatch, *paths, **env):
    """Run `platform/check deep` with `uv` and `npm` shimmed, and return the calls."""
    bin_dir = tmp_path / "bin"
    write_shim(bin_dir, "uv", DEEP_SHIM)
    write_shim(bin_dir, "npm", DEEP_SHIM)
    log = tmp_path / "shims.log"
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("SHIM_LOG", str(log))
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    result = subprocess.run(
        [str(CHECK), "deep", *paths],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPO_ROOT,
    )
    calls = log.read_text().splitlines() if log.exists() else []
    return result, calls


def tools(calls):
    """The tool each call ran: the `uv run` tool or the npm script."""
    return [c.split()[2] if c.startswith("uv") else c.split()[5] for c in calls]


PY = "apps/development/development/slug.py"
TS = "platform/ui/src/lib/zoom.ts"
TSX = "platform/ui/src/App.tsx"


def test_deep_runs_all_four_tools_over_the_given_paths(tmp_path, monkeypatch):
    result, calls = deep(tmp_path, monkeypatch, PY, TS)

    assert result.returncode == 0, result.stdout + result.stderr
    assert calls == [
        f"uv run vulture {PY} platform/vulture_whitelist.py",
        f"uv run pylint --disable=all --enable=duplicate-code {PY}",
        f"npm --prefix platform/ui run --silent deep:dup -- {REPO_ROOT / TS}",
        f"npm --prefix platform/ui run --silent deep:dead -- {REPO_ROOT / TS}",
    ]


def test_deep_sends_each_path_only_to_the_tools_of_its_language(tmp_path, monkeypatch):
    result, calls = deep(tmp_path, monkeypatch, PY, TSX, "platform/check")

    assert result.returncode == 0, result.stdout + result.stderr
    assert tools(calls) == ["vulture", "pylint", "deep:dup", "deep:dead"]
    assert all(TSX not in c for c in calls[:2])
    assert all(PY not in c for c in calls[2:])
    assert "deep: ignoring platform/check (not Python or TypeScript)" in result.stderr
    assert all("platform/check" not in c for c in calls)


def test_deep_ignores_a_missing_path(tmp_path, monkeypatch):
    result, calls = deep(tmp_path, monkeypatch, PY, "gone/deleted.py")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "deep: ignoring gone/deleted.py (not found)" in result.stderr
    assert all("deleted.py" not in c for c in calls)
    assert tools(calls) == ["vulture", "pylint"]


def test_deep_sends_a_directory_to_all_four_tools(tmp_path, monkeypatch):
    result, calls = deep(tmp_path, monkeypatch, "platform/core")

    assert result.returncode == 0, result.stdout + result.stderr
    assert tools(calls) == ["vulture", "pylint", "deep:dup", "deep:dead"]


def test_deep_skips_python_tools_when_given_only_typescript(tmp_path, monkeypatch):
    result, calls = deep(tmp_path, monkeypatch, TSX)

    assert result.returncode == 0, result.stdout + result.stderr
    assert tools(calls) == ["deep:dup", "deep:dead"]
    assert "--- vulture/pylint: skipped (no Python path) ---" in result.stdout


def test_deep_skips_typescript_tools_when_given_only_python(tmp_path, monkeypatch):
    result, calls = deep(tmp_path, monkeypatch, PY)

    assert result.returncode == 0, result.stdout + result.stderr
    assert tools(calls) == ["vulture", "pylint"]
    assert "--- jscpd/knip: skipped (no TypeScript path) ---" in result.stdout


def test_deep_with_every_path_ignored_runs_nothing(tmp_path, monkeypatch):
    result, calls = deep(tmp_path, monkeypatch, "platform/check", "README.md")

    assert result.returncode == 0, result.stdout + result.stderr
    assert calls == []


def test_deep_passes_a_python_path_with_a_space_as_one_argument(tmp_path, monkeypatch):
    spaced = tmp_path / "a b.py"
    spaced.write_text("")
    result, calls = deep(tmp_path, monkeypatch, str(spaced))

    assert result.returncode == 0, result.stdout + result.stderr
    assert calls[0] == f"uv run vulture {spaced} platform/vulture_whitelist.py"
    assert "a b.py" in calls[0]


def test_deep_passes_findings_through_without_failing(tmp_path, monkeypatch):
    """Each tool's own found-something exit code is review input, not a failure."""
    result, calls = deep(
        tmp_path,
        monkeypatch,
        "platform/core/config.py",
        SHIM_EXIT_vulture="3",
        SHIM_EXIT_pylint="8",
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert len(calls) == 2


def test_deep_fails_when_a_tool_could_not_run(tmp_path, monkeypatch):
    result, calls = deep(tmp_path, monkeypatch, PY, TS, SHIM_EXIT="9")

    assert result.returncode != 0
    assert "could not run (exit 9)" in result.stderr
    # Every tool still ran: one that cannot run does not stop the others.
    assert tools(calls) == ["vulture", "pylint", "deep:dup", "deep:dead"]


def test_deep_fails_when_a_typescript_tool_could_not_run(tmp_path, monkeypatch):
    result, calls = deep(tmp_path, monkeypatch, PY, TS, SHIM_EXIT_dup="9")

    assert result.returncode != 0
    assert "jscpd (duplicate code) could not run (exit 9)" in result.stderr
    assert tools(calls) == ["vulture", "pylint", "deep:dup", "deep:dead"]


def test_deep_without_a_path_says_how_to_call_it(tmp_path, monkeypatch):
    result, calls = deep(tmp_path, monkeypatch)

    assert result.returncode == 2
    assert "usage: platform/check deep <path>..." in result.stderr
    assert calls == []


def test_deep_is_not_part_of_the_whole_check():
    """Only its own entry runs it: `all` is unchanged."""
    script = CHECK.read_text()
    assert "all) check_python; check_ui ;;" in script
    assert 'deep) check_deep "$@" ;;' in script
    assert script.count("check_deep") == 2


SETUP = REPO_ROOT / "platform" / "setup"


def test_setup_installs_the_pinned_extensions_from_any_directory(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    log = tmp_path / "npm.log"
    write_shim(bin_dir, "npm", f'echo "$PWD $*" >> {log}')
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")

    result = subprocess.run(
        [str(SETUP)], cwd=tmp_path, capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert log.read_text().splitlines() == [
        f"{REPO_ROOT} ci --silent --prefix apps/development/extensions"
    ]


def test_setup_fails_when_the_install_fails(tmp_path, monkeypatch):
    write_shim(tmp_path / "bin", "npm", "exit 7")
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")

    result = subprocess.run([str(SETUP)], capture_output=True, text=True, check=False)

    assert result.returncode == 7


def test_the_check_script_and_readme_name_no_mutation_tool():
    for path in (CHECK, REPO_ROOT / "README.md"):
        assert "mutmut" not in path.read_text(), path


# `uv run pytest` leaves a process behind, as a test run that orphans a child does.
TESTS_SHIM = """
{ printf uv; printf ' %q' "$@"; echo; } >> "$SHIM_LOG"
if [ "$2" = pytest ] && [ -n "${SHIM_ORPHAN:-}" ]; then
    sleep 60 > /dev/null 2>&1 &
    echo $! > "$SHIM_ORPHAN"
fi
"""


def shimmed_tests_run(tmp_path, monkeypatch) -> tuple[Path, Path]:
    """Shim what `platform/check tests` runs; return its lock file and call log."""
    bin_dir = tmp_path / "bin"
    write_shim(bin_dir, "uv", TESTS_SHIM)
    write_shim(bin_dir, "npm", "")
    write_shim(bin_dir, "nproc", 'echo "${SHIM_NPROC:-16}"')
    lock = tmp_path / "check.lock"
    log = tmp_path / "shims.log"
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("SHIM_LOG", str(log))
    # The suite may itself be running under the real lock.
    monkeypatch.setenv("ROBOT_CHECK_LOCK", str(lock))
    return lock, log


def test_the_check_tests_wait_for_another_run_to_finish(tmp_path, monkeypatch):
    lock, log = shimmed_tests_run(tmp_path, monkeypatch)

    with lock.open("w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        with subprocess.Popen(
            [str(CHECK), "tests"], stderr=subprocess.PIPE, text=True
        ) as check:
            assert check.stderr
            # Bounded: a run that waits without saying so would never write.
            spoke, _, _ = select.select([check.stderr], [], [], 60)
            said = check.stderr.readline() if spoke else ""
            ran_while_held = log.exists() and "pytest" in log.read_text()
            fcntl.flock(held, fcntl.LOCK_UN)
            code = check.wait(timeout=60)

    assert "waiting for another run" in said
    assert not ran_while_held
    assert code == 0
    assert log.read_text().splitlines()[-2:] == [
        "uv run pytest -q -n 8",
        "uv run python -m core migrations-check",
    ]


def test_a_process_left_by_the_tests_does_not_keep_the_lock(tmp_path, monkeypatch):
    lock, _ = shimmed_tests_run(tmp_path, monkeypatch)
    orphan = tmp_path / "orphan.pid"
    monkeypatch.setenv("SHIM_ORPHAN", str(orphan))

    subprocess.run([str(CHECK), "tests"], check=True, capture_output=True)

    try:
        with lock.open("w") as after:
            fcntl.flock(after, fcntl.LOCK_EX | fcntl.LOCK_NB)
    finally:
        os.kill(int(orphan.read_text()), signal.SIGKILL)


@pytest.mark.parametrize(("cpus", "workers"), [(16, 8), (4, 4)])
def test_the_check_tests_use_a_worker_per_cpu_up_to_eight(
    tmp_path, monkeypatch, cpus, workers
):
    _, log = shimmed_tests_run(tmp_path, monkeypatch)
    monkeypatch.setenv("SHIM_NPROC", str(cpus))

    subprocess.run([str(CHECK), "tests"], check=True, capture_output=True)

    assert f"uv run pytest -q -n {workers}" in log.read_text().splitlines()


def test_the_check_tests_given_arguments_run_only_those_under_the_lock(
    tmp_path, monkeypatch
):
    lock, log = shimmed_tests_run(tmp_path, monkeypatch)
    arguments = ["platform/tests/test_db.py", "-k", "a b"]

    with lock.open("w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        with subprocess.Popen(
            [str(CHECK), "tests", *arguments], stderr=subprocess.PIPE, text=True
        ) as check:
            assert check.stderr
            spoke, _, _ = select.select([check.stderr], [], [], 60)
            said = check.stderr.readline() if spoke else ""
            fcntl.flock(held, fcntl.LOCK_UN)
            code = check.wait(timeout=60)

    assert "waiting for another run" in said
    assert code == 0
    # No migrations check: that belongs to the whole run.
    assert log.read_text().splitlines() == [
        r"uv run pytest -q -n 8 platform/tests/test_db.py -k a\ b"
    ]


def test_the_check_tests_after_setting_up(tmp_path, monkeypatch):
    _, log = shimmed_tests_run(tmp_path, monkeypatch)
    write_shim(tmp_path / "bin", "npm", 'echo "npm $*" >> "$SHIM_LOG"')

    subprocess.run([str(CHECK), "tests"], check=True, capture_output=True)

    assert [line.split()[0] for line in log.read_text().splitlines()][:2] == [
        "npm",
        "uv",
    ]
