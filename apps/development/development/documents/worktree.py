"""Putting working documents into a Step's worktree, read-only."""

import os
import shutil
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from development.documents.index import DOCUMENT_FILE

if TYPE_CHECKING:
    from development.models import DevDocumentRow

# Where a Step finds the documents it may read, inside its worktree.
WORKING_DOCUMENTS_DIR: Final = ".working-documents"


@dataclass(frozen=True)
class WorkingDocument:
    """A version a Step may read, and where it is copied to in the worktree."""

    label: str
    row: DevDocumentRow
    name: str

    @property
    def relative(self) -> str:
        """Return the document file's path relative to the worktree."""
        return f"{WORKING_DOCUMENTS_DIR}/{self.name}/{DOCUMENT_FILE}"


def _writable(path: Path) -> None:
    """Make `path` and everything under it writable, so it can be removed."""
    for root, dirs, files in os.walk(path):
        for name in [*dirs, *files]:
            (Path(root) / name).chmod(stat.S_IRWXU)
    path.chmod(stat.S_IRWXU)


def place(workdir: Path, documents: list[WorkingDocument]) -> None:
    """Write `documents` read-only into the worktree, replacing what was there."""
    target = workdir / WORKING_DOCUMENTS_DIR
    if target.exists():
        _writable(target)
        shutil.rmtree(target)
    if not documents:
        return
    for document in documents:
        directory = target / document.name
        directory.mkdir(parents=True)
        (directory / DOCUMENT_FILE).write_text(document.row.body)
    for root, dirs, files in os.walk(target):
        for name in files:
            (Path(root) / name).chmod(stat.S_IRUSR)
        for name in dirs:
            (Path(root) / name).chmod(stat.S_IRUSR | stat.S_IXUSR)
    target.chmod(stat.S_IRUSR | stat.S_IXUSR)


def exclude_working_documents(workdir: Path) -> None:
    """Add the working documents directory to the worktree's git excludes.

    A Session then never sees it as a change to commit.
    """
    exclude = Path(
        subprocess.run(
            [
                "git",
                "-C",
                str(workdir),
                "rev-parse",
                "--path-format=absolute",
                "--git-path",
                "info/exclude",
            ],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    )
    line = f"/{WORKING_DOCUMENTS_DIR}/"
    existing = exclude.read_text() if exclude.exists() else ""
    if line in existing.splitlines():
        return
    exclude.parent.mkdir(parents=True, exist_ok=True)
    separator = "" if not existing or existing.endswith("\n") else "\n"
    exclude.write_text(f"{existing}{separator}{line}\n")
