"""The header Core builds when a Note is raised, from rows, the manifest and the app."""

import logging
from typing import TYPE_CHECKING

from sqlalchemy import select

from core.inbox.names import task_name
from core.inbox.notes import Envelope, NoteLink, Ref, StepRef
from core.registry import NoteLinkSource
from core.work.projects.models import ProjectRow
from core.work.steps.models import StepRow
from core.work.tasks.models import TaskRow

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.orm import Session

    from core.inbox.notes import NoteRaiseRequested
    from core.registry import InstalledApp

LOGGER = logging.getLogger(__name__)
PURPOSE_LIMIT = 200


def _purpose(description: str) -> str | None:
    line = next((x.strip() for x in description.splitlines() if x.strip()), None)
    return None if line is None else line[:PURPOSE_LIMIT]


def _step_of(db: Session, request: NoteRaiseRequested) -> StepRow | None:
    if request.step_id is not None:
        return db.get(StepRow, request.step_id)
    if request.task_id is None:
        return None
    return db.scalars(
        select(StepRow)
        .where(StepRow.task_id == request.task_id)
        .order_by(StepRow.id.desc())
    ).first()


def _links(
    db: Session, installed: InstalledApp | None, request: NoteRaiseRequested
) -> list[NoteLink]:
    runtime = None if installed is None else installed.runtime
    if not isinstance(runtime, NoteLinkSource):
        return []
    try:
        return runtime.note_links(db, request.project_id, request.task_id)
    except Exception:
        LOGGER.exception("note_links failed; the Note has no app links")
        return []


def build_envelope(
    db: Session,
    apps: Mapping[str, InstalledApp],
    app: str,
    request: NoteRaiseRequested,
) -> Envelope | None:
    """Build the header of a Manager's Note about a Project or Task, or None.

    A Project or Task that does not exist leaves that part empty.
    """
    if request.project_id is None and request.task_id is None:
        return None
    installed = apps.get(app)
    project = (
        None if request.project_id is None else db.get(ProjectRow, request.project_id)
    )
    task = None if request.task_id is None else db.get(TaskRow, request.task_id)
    step = _step_of(db, request)
    links = []
    if project is not None:
        links.append(NoteLink(label="Project", url=f"#/projects/{project.id}"))
    if task is not None:
        links.append(NoteLink(label="Task", url=f"#/tasks/{task.id}"))
    stages: list[str] = []
    if installed is not None:
        manifest = installed.manifest
        if task is not None and task.task_type in manifest.task_types:
            spec = manifest.task_types[task.task_type]
            stages = list(spec.stages or spec.steps)
        elif task is None and project is not None:
            stages = list(manifest.project_steps)
    return Envelope(
        project=None
        if project is None
        else Ref(id=project.id, name=project.title, url=f"#/projects/{project.id}"),
        task=None
        if task is None
        else Ref(
            id=task.id,
            name=task_name(task.title, task.id),
            url=f"#/tasks/{task.id}",
        ),
        step=None if step is None else StepRef(id=step.id, kind=step.kind),
        stages=stages,
        stage=None if step is None else step.kind,
        purpose=None if task is None else _purpose(task.description),
        links=[*links, *_links(db, installed, request)],
    )
