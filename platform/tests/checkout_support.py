"""Temporary git checkouts and command shims for testing the deploy scripts.

`isolate_git` points git at a config of its own, so a test's commits and pulls
ignore the developer's settings. `write_shim` puts a stub command on a
directory that the test puts first on `PATH`.
"""

import subprocess
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def git(cwd: Path, *args: str) -> str:
    """Run git in `cwd` and return its stripped output."""
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def isolate_git(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Give git (and every subprocess) a config of its own with an identity."""
    config = tmp_path / "gitconfig"
    config.write_text(
        "[user]\n\tname = Test\n\temail = test@example.com\n"
        "[init]\n\tdefaultBranch = main\n"
    )
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


def commit(repo: Path, files: dict[str, str], message: str) -> str:
    """Write `files` (path relative to `repo`: content), commit them, return the SHA."""
    for name, content in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def write_shim(bin_dir: Path, name: str, body: str) -> None:
    """Write an executable bash script `bin_dir/name` running `body`."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    shim = bin_dir / name
    shim.write_text(f"#!/usr/bin/env bash\nset -euo pipefail\n{body}\n")
    shim.chmod(0o755)
