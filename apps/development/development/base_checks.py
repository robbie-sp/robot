"""The checks of a base branch: the item they give, and the red or green recorded.

A repository's base branch is red from its first failed check until every check
of its latest commit passes. The state is read from GitHub by the sweep and
recorded when its item arrives (`development.projectors`).
"""

from typing import TYPE_CHECKING, NamedTuple

from sqlalchemy import select

from core.sources import RawItem
from core.work import ProjectRow
from development.models import DevProjectRow, DevRepositoryRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.tools.github import BranchChecks, GitHubTool

RED_KIND = "base_red"
GREEN_KIND = "base_green"
BASE_KINDS = (RED_KIND, GREEN_KIND)


class BaseChange(NamedTuple):
    """What a base item says: the branch turned red or green at commit `sha`."""

    repo: str
    branch: str
    kind: str
    sha: str


def watched(db: Session) -> list[tuple[str, str]]:
    """Return the repo and base branch of every active Project, each pair once."""
    rows = db.execute(
        select(DevProjectRow.repo, DevProjectRow.base_branch)
        .join(ProjectRow, ProjectRow.id == DevProjectRow.project_id)
        .where(ProjectRow.state == "active")
        .distinct()
        .order_by(DevProjectRow.repo, DevProjectRow.base_branch)
    )
    return [(repo, branch) for repo, branch in rows]


def active_projects(db: Session, repo: str, branch: str) -> list[ProjectRow]:
    """Return the active Projects built on `branch` of `repo`, oldest first."""
    return list(
        db.scalars(
            select(ProjectRow)
            .join(DevProjectRow, DevProjectRow.project_id == ProjectRow.id)
            .where(
                ProjectRow.state == "active",
                DevProjectRow.repo == repo,
                DevProjectRow.base_branch == branch,
            )
            .order_by(ProjectRow.id)
        )
    )


def is_red(db: Session, repo: str, branch: str) -> bool:
    """Whether `branch` of `repo` is recorded red; one never recorded is green."""
    row = db.get(DevRepositoryRow, (repo, branch))
    return row is not None and row.red


def base_is_red(db: Session, project_id: int | None) -> bool:
    """Whether the base branch a Development Project is built on is red.

    A Step of no Project has no base branch, so none that is red.
    """
    if project_id is None:
        return False
    project = db.get_one(DevProjectRow, project_id)
    return is_red(db, project.repo, project.base_branch)


def read_change(
    db: Session, tool: GitHubTool, repo: str, branch: str
) -> RawItem | None:
    """Return the item of a base branch that turned red or green, or None.

    The item's id ends with that of the previous change's item, so one commit can
    change state again, as a rerun on GitHub makes it.
    """
    row = db.get(DevRepositoryRow, (repo, branch))
    found = tool.branch_checks(repo, branch)
    red = _verdict(found)
    if red is None or red == (row is not None and row.red):
        return None
    kind = RED_KIND if red else GREEN_KIND
    previous = 0 if row is None else row.item_id
    failed = [check for check in found.checks if check.state == "fail"]
    return RawItem(
        external_id=f"{repo}:{branch}:{kind}:{found.sha}:{previous}",
        kind=kind,
        originator=(failed or found.checks)[0].app,
        verified=True,
        body=(
            ", ".join(f"[{check.name}]({check.url})" for check in failed)
            if red
            else "Every check passed."
        ),
        url=f"https://github.com/{repo}/commit/{found.sha}",
        path=None,
        line=None,
    )


def _verdict(found: BranchChecks) -> bool | None:
    """Return whether the checks make the branch red; None if they change nothing."""
    if any(check.state == "fail" for check in found.checks):
        return True
    passed = found.checks and all(check.state == "pass" for check in found.checks)
    if passed and not found.running:
        return False
    return None


def parse_change(external_id: str) -> BaseChange:
    """Read what a base item's id says; a git branch name holds no colon."""
    repo, branch, kind, sha, _previous = external_id.split(":")
    return BaseChange(repo, branch, kind, sha)
