"""The check script's parts: what each runs, and that the contracts bite."""

import subprocess

from core.config import REPO_ROOT

CHECK = REPO_ROOT / "platform" / "check"


def run_check(part, *args):
    return subprocess.run(
        [str(CHECK), part, *args], capture_output=True, text=True, check=False
    )


def test_check_script_is_valid_executable_bash():
    result = subprocess.run(
        ["bash", "-n", str(CHECK)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    assert CHECK.stat().st_mode & 0o111


def test_lint_runs_the_import_contracts():
    assert "uv run lint-imports" in CHECK.read_text()


# Used, so that ruff's unused-import rule does not catch it before the contract.
PROBE = '''"""A throwaway module that breaks the Core-imports-no-app contract."""

import development.app

RUNTIME = development.app.Development
'''


def test_lint_fails_when_core_imports_an_app():
    """A throwaway module importing an app breaks the contract by name."""
    planted = REPO_ROOT / "platform" / "core" / "zz_boundary_probe.py"
    planted.write_text(PROBE)
    try:
        result = run_check("lint")
    finally:
        planted.unlink()
    assert result.returncode != 0
    output = result.stdout + result.stderr
    assert "Core does not import an app" in output
    assert "BROKEN" in output
