"""Reactions at the Project level: owner Notes, Project plan Steps, abandonment."""

from typing import TYPE_CHECKING

from pydantic import JsonValue  # noqa: TC002 (annotation of a runtime signature)
from sqlalchemy import select

from core.inbox import NoteClearRequested, NoteRaised, NoteRow
from core.work import (
    ProjectAbandoned,
    ProjectCompleted,
    ProjectCreateRequested,
    ProjectPlanChangeRequested,
    ProjectRow,
    StepRow,
    TaskCreateRequested,
)
from development.context import design_doc_dir
from development.manager.notes import empty_breakdown_note, info_note
from development.manager.schedule import AWAITING_ANSWER_KINDS
from development.models import (
    DevProjectRow,
    DevProjectSubject,
    OwnerNoteSubject,
    project_id_of,
)
from development.outcomes import ProjectPlanOutcome
from development.slug import slugify
from development.steps import StepInput

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.history import FactRow
    from development.manager.manager import Manager

TITLE_MAX = 80
PROJECT_COMPLETED = "Project complete"
CLEANUP_TITLE = "Clean up design documents"


def _unique_slug(db: Session, title: str, note_id: int) -> str:
    base = slugify(title, f"project-{note_id}")
    taken = set(db.scalars(select(DevProjectRow.slug)))
    slug, suffix = base, 2
    while slug in taken:
        slug, suffix = f"{base}-{suffix}", suffix + 1
    return slug


def _create_project(
    manager: Manager, db: Session, note_id: int, repo: str, text: str
) -> int:
    """Create a Project from an owner Note's text, with its closing cleanup Task.

    Return the Project's id.
    """
    title = text.strip().splitlines()[0][:TITLE_MAX].strip()
    slug = _unique_slug(db, title, note_id)
    subject = DevProjectSubject(
        repo=repo, base_branch=manager.config.base_branch, slug=slug
    )
    manager.submit(
        db,
        ProjectCreateRequested(
            title=title,
            goal=text,
            subject=subject.model_dump(),
            owner_note_id=note_id,
        ),
    )
    project_id = db.scalars(
        select(DevProjectRow.project_id).where(DevProjectRow.slug == slug)
    ).one()
    manager.submit(
        db,
        TaskCreateRequested(
            project_id=project_id,
            task_type="cleanup",
            title=CLEANUP_TITLE,
            description=(
                f"Delete {design_doc_dir(slug)} after moving what must last "
                "into code or long-lived documents."
            ),
            closing=True,
        ),
        project_id=project_id,
    )
    return project_id


def owner_note(
    manager: Manager, db: Session, _fact: FactRow, raised: NoteRaised
) -> None:
    """Start a plan Step for an owner's Note.

    A Note about a Project revisits its plan; any other creates a Project for
    the repo its `subject` names.
    """
    text = raised.body_md
    if raised.target_project_id is not None:
        project_id = raised.target_project_id
        inp = StepInput(owner_text=text, owner_asked=True)
        reason = "Project plan Step started"
    else:
        repo = OwnerNoteSubject.model_validate(raised.subject).repo
        project_id = _create_project(manager, db, raised.note_id, repo, text)
        inp = StepInput(owner_text=text, breakdown=True)
        reason = "Project created"
    manager.start_step(db, "plan", project_id, None, inp)
    manager.submit(
        db,
        NoteClearRequested(
            note_id=raised.note_id, reason=reason, link=f"#/projects/{project_id}"
        ),
        project_id=project_id,
    )


def start_project_plan(manager: Manager, db: Session, project_id: int) -> None:
    """Start a Project plan Step to revisit the plan."""
    manager.start_step(db, "plan", project_id, None, StepInput())


def project_plan_done(
    manager: Manager, db: Session, step: StepRow, result: dict[str, JsonValue]
) -> None:
    """Submit a Project plan Step's proposed change at its gate.

    An empty change submits nothing: a new Project's breakdown asks the owner
    to retry or abandon, and a plan Step the owner asked for says so.
    """
    outcome = ProjectPlanOutcome.model_validate(result)
    if outcome.plan_change is None:
        msg = f"done Project plan Step {step.id} has no plan_change"
        raise ValueError(msg)
    inp = StepInput.from_json(step.input)
    if outcome.plan_change.is_empty:
        project = db.get_one(ProjectRow, step.project_id)
        if inp.breakdown:
            manager.note(db, empty_breakdown_note(project, step.id, outcome.summary))
        elif inp.owner_asked:
            manager.note(
                db,
                info_note(
                    f"No plan change: {project.title}",
                    outcome.summary,
                    project_id=project.id,
                ),
            )
        return
    manager.submit(
        db,
        ProjectPlanChangeRequested(
            project_id=project_id_of(step),
            step_id=step.id,
            change=outcome.plan_change.to_core(),
            summary=outcome.summary,
            breakdown=inp.breakdown,
        ),
        project_id=step.project_id,
        step_id=step.id,
    )


def project_abandoned(
    manager: Manager, db: Session, _fact: FactRow, abandoned: ProjectAbandoned
) -> None:
    """Clear the Project's open Notes and withdraw its held Requests."""
    manager.withdraw_held(db, "Project abandoned", project_id=abandoned.project_id)
    manager.clear_open_notes(db, "Project abandoned", project_id=abandoned.project_id)


def project_completed(
    manager: Manager, db: Session, _fact: FactRow, completed: ProjectCompleted
) -> None:
    """Withdraw the Project's held Requests; clear Notes whose answer is moot.

    Those are the withdrawn Requests' Review Notes and the steer and decide
    Notes about a Step. Info Notes and the restart Decide Note stay open: they
    still matter after the Project ends.
    """
    project_id = completed.project_id
    manager.withdraw_held(db, PROJECT_COMPLETED, project_id=project_id)
    open_notes = db.scalars(
        select(NoteRow)
        .where(
            NoteRow.state == "open",
            NoteRow.raised_by == manager.name,
            NoteRow.project_id == project_id,
        )
        .order_by(NoteRow.id)
    )
    for note in list(open_notes):
        if note.kind == "review" or (
            note.kind in AWAITING_ANSWER_KINDS and "step_id" in note.provenance
        ):
            manager.clear_note(db, note.id, PROJECT_COMPLETED)
