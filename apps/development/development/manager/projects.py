"""Reactions at the Project level: owner Notes, Project Steps, abandonment."""

from typing import TYPE_CHECKING

from pydantic import JsonValue  # noqa: TC002 (annotation of a runtime signature)
from sqlalchemy import select

from core.history import FactRow
from core.inbox import NoteClearRequested, NoteForwarded, NoteRaised, NoteRow
from core.work import (
    ProjectAbandoned,
    ProjectCompleted,
    ProjectCompleteRequested,
    ProjectCreateRequested,
    ProjectPlanChangeRequested,
    ProjectRow,
    StepAccepted,
    StepAcceptRequested,
    StepRow,
    TaskCreateRequested,
    TaskRow,
)
from development import documents
from development.forks import done_fact_id
from development.manager import schedule
from development.manager.notes import empty_breakdown_note, info_note
from development.manager.schedule import AWAITING_ANSWER_KINDS
from development.models import (
    DevProjectRow,
    DevProjectSubject,
    OwnerNoteSubject,
    project_id_of,
)
from development.outcomes import DocumentOutcome, ProjectPlanOutcome, ValidateOutcome
from development.slug import slugify
from development.steps import StepInput

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from development.manager.manager import Manager

TITLE_MAX = 80
PROJECT_COMPLETED = "Project complete"
CLOSING_TITLE = "Project review: refactor and pitfalls"


def _unique_slug(db: Session, title: str, note_id: int) -> str:
    base = slugify(title, f"project-{note_id}")
    taken = set(db.scalars(select(DevProjectRow.slug)))
    slug, suffix = base, 2
    while slug in taken:
        slug, suffix = f"{base}-{suffix}", suffix + 1
    return slug


def _create_project(  # noqa: PLR0913
    manager: Manager,
    db: Session,
    note_id: int,
    repo: str,
    text: str,
    *,
    is_design: bool = False,
) -> int:
    """Create a Project from an owner Note's text, with its closing review Task.

    With `is_design` the text is also stored as the Project's design, staged: the
    Project's design Step checks and completes it, and the owner accepts it.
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
            task_type="project_review",
            title=CLOSING_TITLE,
            description=(
                "Review everything this Project changed, with every lens and "
                "the deep checks; refactor what the review finds; add the "
                "pitfall entries it proposes."
            ),
            closing=True,
        ),
        project_id=project_id,
    )
    if is_design:
        documents.store(
            db,
            principal=manager.name,
            project_id=project_id,
            kind=documents.PROJECT_DESIGN,
            text=text,
            source="owner_note",
            state="staged",
        )
    return project_id


def _clear_note(
    manager: Manager, db: Session, note_id: int, project_id: int, reason: str
) -> None:
    manager.submit(
        db,
        NoteClearRequested(
            note_id=note_id, reason=reason, link=f"#/projects/{project_id}"
        ),
        project_id=project_id,
    )


def project_note(
    manager: Manager, db: Session, fact: FactRow, raised: NoteRaised
) -> None:
    """Ask the Manager what the owner's Note about a Project wants done.

    A done Project has no Manager to ask: its Note starts a plan Step.
    """
    if raised.target_project_id is None:
        msg = f"Note {raised.note_id} is about no Project"
        raise ValueError(msg)
    project_id = raised.target_project_id
    if db.get_one(ProjectRow, project_id).state == "done":
        # The Manager judges only an active Project, so a done one goes straight
        # to the plan Step, the one Step it takes.
        inp = StepInput(owner_text=raised.body_md, owner_asked=True)
        manager.start_step(db, "plan", project_id, None, inp)
        _clear_note(
            manager, db, raised.note_id, project_id, "Project plan Step started"
        )
        return
    manager.ask(db, project_id, None, "owner_note", fact.id)
    _clear_note(manager, db, raised.note_id, project_id, "The Manager is judging it")


def flag_response(manager: Manager, db: Session, note: NoteRow, text: str) -> None:
    """Ask the Manager what follows the owner's response to a flag Note.

    The Manager reads the response with the flag it answers, so it can propose
    a plan change or say that nothing needs to change. A finished Project asks
    nothing, so the owner is told the response was not acted on.
    """
    project = db.get_one(ProjectRow, note.project_id)
    if project.state != "active":
        manager.note(
            db,
            info_note(
                f"Response not acted on: {project.title}",
                f"The Project is {project.state}, so no plan Step can start. "
                f"Your response:\n\n{text}",
                project_id=project.id,
            ),
        )
        return
    step = db.get_one(StepRow, int(note.provenance["step_id"]))
    manager.ask(db, project.id, None, "flag", done_fact_id(db, step), owner_text=text)


def forwarded_note(
    manager: Manager, db: Session, _fact: FactRow, forwarded: NoteForwarded
) -> None:
    """Create a Project for the repo the forwarded owner Note's `subject` names.

    The Note's text is the Project's goal; the new Project's design Step designs
    it, from the Note's own design if it holds one, and the plan Step that follows
    the accepted design breaks it down. The Note is cleared with a link to the
    Project.
    """
    raised = NoteRaised.model_validate(
        db.scalars(
            select(FactRow.payload).where(
                FactRow.type == "NoteRaised", FactRow.request_id == forwarded.note_id
            )
        ).one()
    )
    subject = OwnerNoteSubject.model_validate(raised.subject)
    project_id = _create_project(
        manager,
        db,
        raised.note_id,
        subject.repo,
        raised.body_md,
        is_design=subject.document == documents.PROJECT_DESIGN,
    )
    start_project_design(manager, db, project_id, StepInput(owner_text=raised.body_md))
    _clear_note(manager, db, raised.note_id, project_id, "Project created")


def start_project_design(
    manager: Manager, db: Session, project_id: int, inp: StepInput
) -> None:
    """Start a Project design Step; the Agent Manager calls it to ask for one."""
    manager.start_step(db, "design", project_id, None, inp)


def project_design_done(
    manager: Manager, db: Session, step: StepRow, result: dict[str, JsonValue]
) -> None:
    """Submit a done Project design Step's document at `accept_project_design`."""
    outcome = DocumentOutcome.model_validate(result)
    manager.submit(
        db,
        StepAcceptRequested(step_id=step.id, summary=outcome.summary),
        project_id=step.project_id,
        step_id=step.id,
    )


def step_accepted(
    manager: Manager, db: Session, _fact: FactRow, accepted: StepAccepted
) -> None:
    """Act on an accepted Project Step: a design starts a plan, a validate ends it."""
    step = db.get_one(StepRow, accepted.step_id)
    if step.task_id is not None:
        return
    if step.kind == "design":
        design_accepted(manager, db, step)
    elif step.kind == "validate":
        project_validated(manager, db, step)


def design_accepted(manager: Manager, db: Session, step: StepRow) -> None:
    """Start the Project plan Step that follows an accepted Project design.

    It is a breakdown while the Project has no Task but its closing one, else a
    revisit of the plan against the changed design, which tells the owner so
    if nothing changes.
    """
    project_id = project_id_of(step)
    has_tasks = db.scalars(
        select(TaskRow.id)
        .where(TaskRow.project_id == project_id, TaskRow.closing.is_(False))
        .limit(1)
    ).first()
    if has_tasks is None:
        inp = StepInput(
            owner_text=db.get_one(ProjectRow, project_id).goal, breakdown=True
        )
    else:
        design = documents.latest(
            db, project_id, None, documents.PROJECT_DESIGN, "accepted"
        )
        version = "" if design is None else f" (version {design.version})"
        inp = StepInput(
            owner_text=(
                f"The Project design{version} was accepted. Check the plan "
                "against it and change it only where it no longer follows."
            ),
            owner_asked=True,
        )
    manager.start_step(db, "plan", project_id, None, inp)


VALIDATE_FAILED_TEXT = (
    "Project validate failed. Plan a Task for each finding below, so that "
    "each finding is fixed by a Task."
)


def validate_if_ready(manager: Manager, db: Session, project_id: int) -> bool:
    """Start the Project validate Step once nothing is left to do or wait for.

    Ready means the Project's Tasks are all done or abandoned and no flag is
    open. A new Step starts when none has run since the last Task Step; a
    passing one that a flag held back is submitted for acceptance.

    Return whether the Project is stalled: ready, with a failed validate that
    nothing has answered, since the plan change it led to was declined or its
    Tasks were abandoned. The Manager is asked what follows (`ask.ask_if_idle`).
    """
    if not schedule.no_open_tasks(db, project_id):
        return False
    if schedule.open_flags(db, project_id):
        return False
    latest = schedule.latest_validate(db, project_id)
    last_task_step = schedule.last_task_step_id(db, project_id)
    if latest is None or (last_task_step is not None and latest.id < last_task_step):
        manager.start_step(db, "validate", project_id, None, StepInput())
    elif latest.state == "done" and _verdict(latest.result) == "pass":
        _submit_acceptance(manager, db, latest)
    else:
        return latest.state == "done"
    return False


def _verdict(result: dict[str, JsonValue] | None) -> str | None:
    return ValidateOutcome.model_validate(result).verdict if result else None


def _submit_acceptance(manager: Manager, db: Session, step: StepRow) -> None:
    summary = ValidateOutcome.model_validate(step.result).summary
    manager.submit(
        db,
        StepAcceptRequested(step_id=step.id, summary=summary),
        project_id=step.project_id,
        step_id=step.id,
    )


def project_validate_done(
    manager: Manager, db: Session, step: StepRow, result: dict[str, JsonValue]
) -> None:
    """Hold a passing Project validate at its gate; plan Tasks for a failure.

    A pass with a flag open waits: the pump submits it once the flag is answered.
    """
    outcome = ValidateOutcome.model_validate(result)
    project_id = project_id_of(step)
    if outcome.verdict == "pass":
        if not schedule.open_flags(db, project_id):
            _submit_acceptance(manager, db, step)
        return
    inp = StepInput(
        findings=outcome.findings,
        owner_asked=True,
        owner_text=VALIDATE_FAILED_TEXT,
        validate_step_id=step.id,
    )
    manager.start_step(db, "plan", project_id, None, inp)


def project_validated(manager: Manager, db: Session, step: StepRow) -> None:
    """Complete the Project whose validate Step the owner accepted; tell the owner."""
    project = db.get_one(ProjectRow, step.project_id)
    if project.state != "active":
        return
    manager.submit(
        db, ProjectCompleteRequested(project_id=project.id), project_id=project.id
    )
    manager.note(
        db,
        info_note(
            f"{PROJECT_COMPLETED}: {project.title}",
            f"Every Task of {project.title!r} is done or abandoned.",
            project_id=project.id,
        ),
    )


def start_project_plan(manager: Manager, db: Session, project_id: int) -> None:
    """Start a Project plan Step to revisit the plan."""
    manager.start_step(db, "plan", project_id, None, StepInput())


def project_plan_done(
    manager: Manager, db: Session, step: StepRow, result: dict[str, JsonValue]
) -> None:
    """Submit a Project plan Step's proposed change at its gate.

    An empty change submits nothing: a new Project's breakdown asks the owner
    to retry or abandon, and a plan Step the owner asked for says so. The plan
    Step of a failed Project validate that finds no Task submits that Step for
    acceptance instead, so the owner decides with its findings in front of them.
    """
    outcome = ProjectPlanOutcome.model_validate(result)
    if outcome.plan_change is None:
        msg = f"done Project plan Step {step.id} has no plan_change"
        raise ValueError(msg)
    inp = StepInput.from_json(step.input)
    if outcome.plan_change.is_empty:
        project = db.get_one(ProjectRow, step.project_id)
        if inp.validate_step_id is not None:
            failed = db.get_one(StepRow, inp.validate_step_id)
            if failed.state == "done":
                _submit_acceptance(manager, db, failed)
        elif inp.breakdown:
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
            note.kind in AWAITING_ANSWER_KINDS
            and ("step_id" in note.provenance or "manage_step_id" in note.provenance)
        ):
            manager.clear_note(db, note.id, PROJECT_COMPLETED)
