import hashlib
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from core.config import Config
from core.preflight import preflight


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_runtime_behind_the_heads(tmp_path):
    """A runtime dir whose `core.db` has no migrations applied, so it would migrate."""
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    with closing(sqlite3.connect(runtime / "core.db")) as db:
        db.execute("CREATE TABLE sentinel (id INTEGER PRIMARY KEY)")
        db.commit()
    return runtime


def test_preflight_migrates_a_copy(tmp_path):
    runtime = make_runtime_behind_the_heads(tmp_path)
    before = digest(runtime / "core.db")

    preflight(Config(runtime_dir=runtime))

    assert digest(runtime / "core.db") == before
    assert [p.name for p in runtime.iterdir()] == ["core.db"]


def test_preflight_runs_without_a_database(tmp_path):
    runtime = tmp_path / "runtime"

    preflight(Config(runtime_dir=runtime))

    assert not runtime.exists()


def test_preflight_raises_when_core_cannot_build(tmp_path):
    runtime = make_runtime_behind_the_heads(tmp_path)

    with pytest.raises(ValueError, match="nope"):
        preflight(Config(runtime_dir=runtime, apps={"nope": {}}))

    assert [p.name for p in runtime.iterdir()] == ["core.db"]


def test_preflight_command_exits_1_with_the_error(tmp_path):
    config = tmp_path / ".config" / "robot" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(f'runtime_dir = "{tmp_path / "runtime"}"\n[apps.nope]\nkey = 1\n')

    result = subprocess.run(
        [sys.executable, "-m", "core", "preflight"],
        capture_output=True,
        text=True,
        check=False,
        env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"},
    )

    assert result.returncode == 1
    assert "nope" in result.stderr
