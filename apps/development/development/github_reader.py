"""The GitHub reader: base branches that turn red or green, and open PRs' items."""

import logging
from typing import TYPE_CHECKING

from sqlalchemy import select

from core.sources import ItemBatch, ReadResult
from core.tools.github import GitHubError
from core.work import TaskRow
from development import base_checks
from development.manager.schedule import CLOSED_TASK_STATES
from development.models import DevProjectRow, DevTaskRow
from development.pr_items import APP, read_pr

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.services import Services

logger = logging.getLogger(__name__)


def _open_prs(db: Session) -> list[tuple[TaskRow, DevTaskRow]]:
    """Return the open Tasks whose PR is open, oldest first."""
    rows = db.execute(
        select(TaskRow, DevTaskRow)
        .join(DevTaskRow, DevTaskRow.task_id == TaskRow.id)
        .where(
            TaskRow.state.not_in(CLOSED_TASK_STATES),
            DevTaskRow.pr_state == "open",
        )
        .order_by(TaskRow.id)
    )
    return [(task, dev_task) for task, dev_task in rows]


def _read_bases(db: Session, services: Services) -> ReadResult:
    """Read the base branch of each active Project for a change of red or green.

    One that GitHub fails to read is logged, reported as an error, left as it was
    and read again at the next sweep.
    """
    batches: list[ItemBatch] = []
    errors: list[str] = []
    for repo, branch in base_checks.watched(db):
        try:
            item = base_checks.read_change(db, services.github, repo, branch)
        except GitHubError as exc:
            logger.exception("reading %s@%s failed; next sweep retries", repo, branch)
            errors.append(f"{repo}@{branch}: {exc}")
            continue
        if item is not None:
            batches.append(
                ItemBatch(app=APP, project_id=None, task_id=None, items=[item])
            )
    return ReadResult(batches=batches, errors=errors)


class GitHubReader:
    """Reads Development's base branches and open PRs through Core's GitHub Tool."""

    channel = "github"

    def due(self, db: Session) -> bool:
        """Whether any Project is active or any open Task has an open PR."""
        return bool(base_checks.watched(db) or _open_prs(db))

    def read(self, db: Session, services: Services) -> ReadResult:
        """Read the base branches, then each open PR; a failed read is skipped.

        A skipped PR is logged, reported as an error and read again at the
        next sweep. The base branches come first, so that a red one is recorded
        before the Manager acts on a PR's failing check.
        """
        bases = _read_bases(db, services)
        batches, errors = list(bases.batches), list(bases.errors)
        for task, dev_task in _open_prs(db):
            repo = db.get_one(DevProjectRow, task.project_id).repo
            number = dev_task.pr_number
            if number is None:
                msg = f"task {task.id}'s PR is open but has no number"
                raise ValueError(msg)
            try:
                items = read_pr(services.github, repo, number)
            except GitHubError as exc:
                logger.exception(
                    "reading %s#%d failed; next sweep retries", repo, number
                )
                errors.append(f"{repo}#{number}: {exc}")
                continue
            batches.append(
                ItemBatch(
                    app=APP, project_id=task.project_id, task_id=task.id, items=items
                )
            )
        return ReadResult(batches=batches, errors=errors)
