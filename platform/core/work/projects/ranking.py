"""The ranking of the active Projects: 1, 2, 3 and so on, with no ties or gaps.

The functions that change it are callable only from a projector.
"""

from typing import TYPE_CHECKING

from sqlalchemy import func, select, update

from core.work.projects.models import ProjectRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def last_rank(db: Session) -> int:
    """Return the lowest rank held, 0 when no Project is ranked."""
    return db.scalars(
        select(func.count()).select_from(ProjectRow).where(ProjectRow.rank.is_not(None))
    ).one()


def rank_last(db: Session, project: ProjectRow) -> None:
    """Give an unranked Project the bottom rank."""
    project.rank = last_rank(db) + 1


def unrank(db: Session, project: ProjectRow) -> None:
    """Take a Project out of the ranking, if it is in it; those below move up."""
    if project.rank is None:
        return
    left = project.rank
    project.rank = None
    db.execute(
        update(ProjectRow)
        .where(ProjectRow.rank > left)
        .values(rank=ProjectRow.rank - 1)
    )


def move(db: Session, project: ProjectRow, rank: int) -> None:
    """Move a ranked Project to `rank`; those between shift by one."""
    unrank(db, project)
    db.execute(
        update(ProjectRow)
        .where(ProjectRow.rank >= rank)
        .values(rank=ProjectRow.rank + 1)
    )
    project.rank = rank
