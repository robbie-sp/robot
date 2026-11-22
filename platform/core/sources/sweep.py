from typing import TYPE_CHECKING

from sqlalchemy import select

from core.history import FactContext, append
from core.sources.facts import ItemArrived
from core.sources.models import ItemRow
from core.sources.readers.github import read_pr
from core.sources.trust import GITHUB_CHANNEL, trust_level
from core.work import ProjectRow, TaskRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.tools.github import GitHubTool

SOURCES_PRINCIPAL = "core:sources"
SELF_ECHO_MARKER = "<!-- robot-agent -->"


def _open_prs(db: Session) -> list[tuple[TaskRow, int]]:
    tasks = db.scalars(
        select(TaskRow)
        .where(TaskRow.state.in_(["active", "blocked"]))
        .order_by(TaskRow.id)
    )
    return [(task, task.pr_number) for task in tasks if task.pr_number is not None]


def open_pr_tasks(db: Session) -> list[TaskRow]:
    """Return the Tasks that have an open pull request: active or blocked with a PR."""
    return [task for task, _ in _open_prs(db)]


def sweep(db: Session, tool: GitHubTool) -> int:
    """Read every open pull request and record each item not yet known.

    Return the number of new items. An item containing the self-echo marker is
    stored already handled.
    """
    arrived = 0
    for task, number in _open_prs(db):
        repo = db.get_one(ProjectRow, task.project_id).repo
        ctx = FactContext(
            principal=SOURCES_PRINCIPAL,
            app=task.app,
            project_id=task.project_id,
            task_id=task.id,
        )
        for raw in read_pr(tool, repo, number):
            known = db.scalars(
                select(ItemRow.id).where(ItemRow.external_id == raw.external_id)
            ).first()
            if known is not None:
                continue
            append(
                db,
                ItemArrived(
                    channel=GITHUB_CHANNEL,
                    kind=raw.kind,
                    external_id=raw.external_id,
                    project_id=task.project_id,
                    task_id=task.id,
                    originator=raw.originator,
                    verified=raw.verified,
                    trust_level=trust_level(
                        db, GITHUB_CHANNEL, raw.originator, verified=raw.verified
                    ),
                    body=raw.body,
                    url=raw.url,
                    path=raw.path,
                    line=raw.line,
                    handled=SELF_ECHO_MARKER in raw.body,
                ),
                ctx,
            )
            arrived += 1
    return arrived
