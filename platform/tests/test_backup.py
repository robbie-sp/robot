import sqlite3
import tarfile
from contextlib import closing
from datetime import datetime, timedelta

from sqlalchemy import func, select

from core.backup import backup
from core.config import Config
from core.history import FactContext, FactRow
from core.inbox import NoteRaiseRequested, NoteResponse

NOW = datetime(2026, 12, 1, 3, 0, 0)  # noqa: DTZ001
STAMP = "20261201-030000"


def test_backup_has_latest_facts_while_db_open(core):
    with core.services.transaction() as db:
        core.services.router.submit(
            db,
            NoteRaiseRequested(
                kind="info",
                title="t",
                body_md="b",
                responses=[NoteResponse(id="ack", label="Ack")],
            ),
            FactContext(principal="manager:development", app="development"),
        )
    (artifact_dir := core.services.config.runtime_dir / "artifacts" / "x").mkdir()
    (artifact_dir / "out.txt").write_text("kept")
    with core.services.engine.connect() as live:
        newest = live.scalar(select(func.max(FactRow.id)))

        written = backup(core.services.config, NOW)

    backups = core.services.config.runtime_dir / "backups"
    assert written == [
        backups / f"core-{STAMP}.db",
        backups / f"artifacts-{STAMP}.tar.gz",
    ]
    with closing(sqlite3.connect(written[0])) as copy:
        assert copy.execute("select max(id) from facts").fetchone() == (newest,)
    with tarfile.open(written[1]) as tar:
        assert "artifacts/x/out.txt" in tar.getnames()
        assert tar.getmember("artifacts/x/out.txt").size == len("kept")


def test_old_backups_pruned(core):
    config = core.services.config
    backups = config.runtime_dir / "backups"
    backups.mkdir()
    old = NOW - timedelta(days=config.backup_keep_days, seconds=1)
    kept = NOW - timedelta(days=config.backup_keep_days)
    old_files = [
        backups / f"core-{old:%Y%m%d-%H%M%S}.db",
        backups / f"artifacts-{old:%Y%m%d-%H%M%S}.tar.gz",
    ]
    kept_files = [
        backups / f"core-{kept:%Y%m%d-%H%M%S}.db",
        backups / f"artifacts-{kept:%Y%m%d-%H%M%S}.tar.gz",
    ]
    for path in [*old_files, *kept_files]:
        path.write_bytes(b"")

    written = backup(config, NOW)

    assert not any(path.exists() for path in old_files)
    assert all(path.exists() for path in [*kept_files, *written])


def test_backup_dir_override_is_created(core, tmp_path):
    config = Config(
        runtime_dir=core.services.config.runtime_dir,
        backup_dir=tmp_path / "synced" / "b",
    )

    written = backup(config, NOW)

    assert [path.parent for path in written] == [tmp_path / "synced" / "b"] * 2
