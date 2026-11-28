import logging
from typing import TYPE_CHECKING

from sqlalchemy import select

from core.history import FactContext, append
from core.sources.facts import ItemArrived
from core.sources.models import ItemRow
from core.sources.readers.github import PrRead, read_pr
from core.sources.trust import GITHUB_CHANNEL, trust_level
from core.tools.github import GitHubError
from core.work import ProjectRow, TaskRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.tools.github import GitHubTool

logger = logging.getLogger(__name__)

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


def read_open_prs(db: Session, tool: GitHubTool) -> list[PrRead]:
    """Read every open pull request; one that GitHub fails to read is skipped.

    A skipped pull request is logged and read again at the next sweep.
    """
    reads: list[PrRead] = []
    for task, number in _open_prs(db):
        repo = db.get_one(ProjectRow, task.project_id).repo
        try:
            items = read_pr(tool, repo, number)
        except GitHubError:
            logger.exception("reading %s#%d failed; next sweep retries", repo, number)
            continue
        reads.append(PrRead(task.id, task.project_id, task.app, items))
    return reads


def record_items(db: Session, reads: list[PrRead]) -> int:
    """Record each item read that is not yet known; return how many were new.

    An item containing the self-echo marker is stored already handled.
    """
    arrived = 0
    for read in reads:
        ctx = FactContext(
            principal=SOURCES_PRINCIPAL,
            app=read.app,
            project_id=read.project_id,
            task_id=read.task_id,
        )
        for raw in read.items:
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
                    project_id=read.project_id,
                    task_id=read.task_id,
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


def sweep(db: Session, tool: GitHubTool) -> int:
    """Read every open pull request and record each new item; return how many."""
    return record_items(db, read_open_prs(db, tool))
