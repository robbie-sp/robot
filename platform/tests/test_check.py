"""The check script's parts: what each runs, and that the contracts bite."""

import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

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


def test_mutmut_also_copy_files_have_a_parent_the_copy_makes():
    mutmut = tomllib.loads(PYPROJECT.read_text())["tool"]["mutmut"]
    made = {Path(source.rstrip("/")).parent for source in mutmut["source_paths"]}
    made.add(Path())
    for entry in mutmut["also_copy"]:
        assert (REPO_ROOT / entry).exists(), f"{entry} does not exist"
        if not entry.endswith("/"):
            assert Path(entry).parent in made, (
                f"{entry} is a single file whose parent mutmut does not create "
                f"in mutants/; copy its directory instead"
            )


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


# `uv run <tool> ...`: the exit code comes from SHIM_EXIT_<tool>, else SHIM_EXIT.
DEEP_SHIM = """
echo "$*" >> "$SHIM_LOG"
per_tool="SHIM_EXIT_$2"
exit "${!per_tool:-${SHIM_EXIT:-0}}"
"""


def deep(tmp_path, monkeypatch, *paths, **env):
    """Run `platform/check deep` with `uv` shimmed, and return its args per line."""
    bin_dir = tmp_path / "bin"
    write_shim(bin_dir, "uv", DEEP_SHIM)
    log = tmp_path / "shims.log"
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("SHIM_LOG", str(log))
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    result = subprocess.run(
        [str(CHECK), "deep", *paths], capture_output=True, text=True, check=False
    )
    calls = log.read_text().splitlines() if log.exists() else []
    return result, calls


def test_deep_runs_all_three_tools_over_the_given_paths(tmp_path, monkeypatch):
    result, calls = deep(tmp_path, monkeypatch, "apps/development/development/slug.py")

    assert result.returncode == 0, result.stdout + result.stderr
    assert calls == [
        (
            "run vulture apps/development/development/slug.py "
            "platform/vulture_whitelist.py"
        ),
        (
            "run pylint --disable=all --enable=duplicate-code "
            "apps/development/development/slug.py"
        ),
        "run mutmut run apps.development.development.slug.*",
    ]


def test_deep_time_boxes_mutation_testing(tmp_path, monkeypatch):
    result, _calls = deep(
        tmp_path,
        monkeypatch,
        "platform/core/slug.py",
        ROBOT_DEEP_MUTATION_MINUTES="3",
    )

    assert "mutmut (surviving mutants, 3m)" in result.stdout
    assert "15m" not in result.stdout


def test_deep_defaults_the_mutation_time_box_to_fifteen_minutes(tmp_path, monkeypatch):
    monkeypatch.delenv("ROBOT_DEEP_MUTATION_MINUTES", raising=False)

    result, _calls = deep(tmp_path, monkeypatch, "platform/core/slug.py")

    assert "mutmut (surviving mutants, 15m)" in result.stdout


def test_deep_passes_findings_through_without_failing(tmp_path, monkeypatch):
    """Each tool's own found-something exit code is review input, not a failure."""
    result, calls = deep(
        tmp_path,
        monkeypatch,
        "platform/core/config.py",
        SHIM_EXIT_vulture="3",
        SHIM_EXIT_pylint="8",
        SHIM_EXIT_mutmut="1",
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert len(calls) == 3


def test_deep_fails_when_a_tool_could_not_run(tmp_path, monkeypatch):
    result, calls = deep(
        tmp_path, monkeypatch, "platform/core/config.py", SHIM_EXIT="9"
    )

    assert result.returncode != 0
    assert "could not run (exit 9)" in result.stderr
    # Every tool still ran: one that cannot run does not stop the others.
    assert len(calls) == 3


def test_deep_fails_when_mutmut_ran_no_mutant(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    write_shim(bin_dir, "uv", 'echo "failed to collect stats. runner returned 1"')
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")

    result = subprocess.run(
        [str(CHECK), "deep", "platform/core/config.py"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "mutmut ran no mutant" in result.stderr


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


def test_the_check_tests_after_setting_up():
    text = CHECK.read_text()
    assert text.index("platform/setup") < text.index("uv run pytest")
