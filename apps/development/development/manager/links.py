"""The links Development adds to the header of a Note about its work."""

from typing import TYPE_CHECKING

from core.inbox import NoteLink
from development.documents import PROJECT_DESIGN, TASK_PLAN, latest
from development.models import DevTaskRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def note_links(
    db: Session, project_id: int | None, task_id: int | None
) -> list[NoteLink]:
    """List the accepted design, the accepted Task plan and the PR diff that exist.

    Each is absent when it does not: a Project with no accepted design, a Task
    with no accepted plan, a Task with no pull request.
    """
    links: list[NoteLink] = []
    if project_id is not None:
        design = latest(db, project_id, None, PROJECT_DESIGN, "accepted")
        if design is not None:
            links.append(
                NoteLink(
                    label=f"Project design v{design.version}",
                    url=f"#/projects/{project_id}",
                )
            )
        plan = (
            None
            if task_id is None
            else latest(db, project_id, task_id, TASK_PLAN, "accepted")
        )
        if plan is not None:
            links.append(
                NoteLink(label=f"Task plan v{plan.version}", url=f"#/tasks/{task_id}")
            )
    task = None if task_id is None else db.get(DevTaskRow, task_id)
    if task is not None and task.pr_url is not None:
        links.append(NoteLink(label="Diff", url=f"{task.pr_url}/files"))
    return links
