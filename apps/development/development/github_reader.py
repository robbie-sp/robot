"""The GitHub reader: the items on the open PRs of Development's Tasks."""

import logging
from typing import TYPE_CHECKING

from sqlalchemy import select

from core.sources import ItemBatch, RawItem, ReadResult
from core.tools.github import GitHubError
from core.work import TaskRow
from development.manager.schedule import CLOSED_TASK_STATES
from development.models import DevProjectRow, DevTaskRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.services import Services
    from core.tools.github import GitHubTool

logger = logging.getLogger(__name__)

APP = "development"


def read_pr(tool: GitHubTool, repo: str, number: int) -> list[RawItem]:
    """Return a pull request's comments, and a state item once merged or closed.

    GitHub authenticates every comment author and merger, so those are verified.
    Who closed a pull request is not reported, so its item names no one and is
    unverified; so is a merge GitHub reports no merger for.
    """
    items = [
        RawItem(
            external_id=comment.external_id,
            kind=comment.kind,
            originator=comment.author,
            verified=True,
            body=comment.body,
            url=comment.url,
            path=comment.path,
            line=comment.line,
        )
        for comment in tool.pr_comments(repo, number)
    ]
    state = tool.pr_view(repo, number)
    if state.state == "merged":
        merger = "unknown" if state.merged_by is None else state.merged_by
        items.append(
            RawItem(
                external_id=f"{repo}#{number}:merged",
                kind="pr_merged",
                originator=merger,
                verified=state.merged_by is not None,
                body=f"Merged by {merger}.",
                url=state.url,
                path=None,
                line=None,
            )
        )
    elif state.state == "closed":
        items.append(
            RawItem(
                external_id=f"{repo}#{number}:closed",
                kind="pr_closed",
                originator="unknown",
                verified=False,
                body="Closed without merging.",
                url=state.url,
                path=None,
                line=None,
            )
        )
    return items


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


class GitHubReader:
    """Reads the open PRs of Development's open Tasks through Core's GitHub Tool."""

    channel = "github"

    def due(self, db: Session) -> bool:
        """Whether any open Task has an open PR."""
        return bool(_open_prs(db))

    def read(self, db: Session, services: Services) -> ReadResult:
        """Read each open PR; one that GitHub fails to read is skipped.

        A skipped PR is logged, reported as an error and read again at the
        next sweep.
        """
        batches: list[ItemBatch] = []
        errors: list[str] = []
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
