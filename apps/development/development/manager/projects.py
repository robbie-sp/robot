"""Reactions at the Project level: owner Notes, Project Steps, abandonment."""

from typing import TYPE_CHECKING

from pydantic import JsonValue  # noqa: TC002 (annotation of a runtime signature)
from sqlalchemy import func, select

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
    TaskRow,
)
from development import documents
from development.manager import schedule
from development.manager.notes import (
    answered_steer,
    empty_breakdown_note,
    info_note,
    review_unplanned_note,
)
from development.manager.schedule import AWAITING_ANSWER_KINDS
from development.models import (
    DevProjectRow,
    DevProjectSubject,
    OwnerNoteSubject,
    project_id_of,
)
from development.outcomes import (
    DocumentOutcome,
    ProjectPlanOutcome,
    ProjectReviewOutcome,
)
from development.situations import done_fact_id
from development.slug import slugify
from development.steps import StepInput

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from development.manager.manager import Manager

TITLE_MAX = 80
PROJECT_COMPLETED = "Project complete"
# The Project Steps that receive the owner's replies to steer flags.
STEERED_KINDS = ("design", "plan")
REVIEW_RECOMMENDED_TEXT = (
    "The Project review recommended the changes below. Plan a Task for each "
    "recommendation worth making, so that each is made by a Task; a pitfall "
    "entry is added by a Task too. Leave out any that are wrong, and say why."
)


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
    """Create a Project from an owner Note's text; it has no Task yet.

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
    reason = (
        "The Manager will judge it once the Project is unpaused"
        if db.get_one(ProjectRow, project_id).paused
        else "The Manager is judging it"
    )
    _clear_note(manager, db, raised.note_id, project_id, reason)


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
    """Act on an accepted Project Step: a design starts a plan, a review decides."""
    step = db.get_one(StepRow, accepted.step_id)
    if step.task_id is not None:
        return
    if step.kind == "design":
        design_accepted(manager, db, step)
    elif step.kind == "review":
        project_review_accepted(manager, db, step)


def design_accepted(manager: Manager, db: Session, step: StepRow) -> None:
    """Start the Project plan Step that follows an accepted Project design.

    It is a breakdown while the Project has no Task but an old closing one, else a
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


def review_if_ready(manager: Manager, db: Session, project_id: int) -> bool:
    """Start the Project review Step once nothing is left to do or wait for.

    Ready means the Project's Tasks are all done or abandoned, at least one is
    done, and no flag is open. A new Step starts when none has run since the
    last Task Step; a finished one that a flag held back is submitted for
    acceptance.

    Return whether the Project is stalled: it has no done Task to review, or
    its latest review was decided and nothing came of it, since the plan change
    it led to was declined or its Tasks were abandoned. The Manager is asked
    what follows (`ask.ask_if_idle`).
    """
    if not schedule.no_open_tasks(db, project_id) or schedule.open_flags(
        db, project_id
    ):
        return False
    latest = schedule.latest_review(db, project_id)
    last_task_step = schedule.last_task_step_id(db, project_id)
    if latest is None or (last_task_step is not None and latest.id < last_task_step):
        if schedule.any_task_done(db, project_id):
            manager.start_step(db, "review", project_id, None, StepInput())
            return False
        return True
    if latest.state != "done":
        return False
    if _review_ended(latest) and not schedule.review_gated(db, latest):
        _submit_acceptance(manager, db, latest)
        return False
    return True


def _review_ended(step: StepRow) -> bool:
    """Whether the review Step finished its work, rather than stopping to ask."""
    return step.result is not None and step.result.get("status") == "done"


def _submit_acceptance(manager: Manager, db: Session, step: StepRow) -> None:
    summary = ProjectReviewOutcome.model_validate(step.result).summary
    manager.submit(
        db,
        StepAcceptRequested(step_id=step.id, summary=summary),
        project_id=step.project_id,
        step_id=step.id,
    )


def project_review_done(
    manager: Manager, db: Session, step: StepRow, result: dict[str, JsonValue]
) -> None:
    """Put a done Project review to the owner at its gate.

    A review done while a flag is open waits: the pump submits it once the flag
    is answered. A flag the review itself raised is a recommendation of its
    round (`ProjectReviewOutcome.all_recommendations`), not a flag Note.
    """
    ProjectReviewOutcome.model_validate(result)
    if not schedule.open_flags(db, project_id_of(step)):
        _submit_acceptance(manager, db, step)


def project_review_accepted(manager: Manager, db: Session, step: StepRow) -> None:
    """Act on the Project review the owner approved.

    Recommendations go to a Project plan Step, which makes them Tasks. A review
    with none and a `pass` completes the Project, unless a Task was added
    meanwhile: the pump then reviews again once it is done.
    """
    outcome = ProjectReviewOutcome.model_validate(step.result)
    project_id = project_id_of(step)
    if recommendations := outcome.all_recommendations():
        inp = StepInput(
            recommendations=recommendations,
            owner_asked=True,
            owner_text=REVIEW_RECOMMENDED_TEXT,
            review_step_id=step.id,
        )
        manager.start_step(db, "plan", project_id, None, inp)
    elif (
        outcome.verdict == "pass"
        and schedule.no_open_tasks(db, project_id)
        and not schedule.open_flags(db, project_id)
    ):
        complete_project(manager, db, project_id)


def complete_project(manager: Manager, db: Session, project_id: int) -> None:
    """Complete the Project if it is active; tell the owner."""
    project = db.get_one(ProjectRow, project_id)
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


def raise_unplanned_review(
    manager: Manager, db: Session, step: StepRow, summary: str, *, declined: bool
) -> None:
    """Ask the owner what follows a review none of whose recommendations became Tasks.

    The plan Step found nothing to plan, or its plan change was declined.
    """
    project = db.get_one(ProjectRow, project_id_of(step))
    manager.note(
        db, review_unplanned_note(project, step.id, summary, declined=declined)
    )


def undelivered_steer(db: Session, project_id: int) -> list[str]:
    """Return the owner's steer on Project Steps' flags that no Step was given.

    Each is a reply with the flag it answers, which the Step sees nowhere else.
    A reply goes to the first Project design or plan Step started after it, so
    these are the ones after the latest such Step. A Step's id is that of the
    Fact that started it, which orders it against the answers.
    """
    latest = db.scalars(
        select(func.max(StepRow.id)).where(
            StepRow.project_id == project_id,
            StepRow.task_id.is_(None),
            StepRow.kind.in_(STEERED_KINDS),
        )
    ).one()
    answers = db.execute(
        select(NoteRow.body_md, FactRow.payload["text"].as_string())
        .select_from(FactRow)
        .join(NoteRow, NoteRow.id == FactRow.payload["note_id"].as_integer())
        .where(
            FactRow.type == "NoteAnswered",
            FactRow.id > (latest or 0),
            NoteRow.project_id == project_id,
            NoteRow.task_id.is_(None),
            NoteRow.provenance["steer"].as_string() == "flag",
        )
        .order_by(FactRow.id)
    )
    return [answered_steer(body_md, reply) for body_md, reply in answers if reply]


def start_project_plan(manager: Manager, db: Session, project_id: int) -> None:
    """Start a Project plan Step to revisit the plan."""
    manager.start_step(db, "plan", project_id, None, StepInput())


def project_plan_done(
    manager: Manager, db: Session, step: StepRow, result: dict[str, JsonValue]
) -> None:
    """Submit a Project plan Step's proposed change at its gate.

    An empty change submits nothing: a new Project's breakdown asks the owner
    to retry or abandon, and a plan Step the owner asked for says so. The plan
    Step of a Project review's recommendations that finds no Task asks the owner
    to accept the Project as it is, or to give guidance.
    """
    outcome = ProjectPlanOutcome.model_validate(result)
    if outcome.plan_change is None:
        msg = f"done Project plan Step {step.id} has no plan_change"
        raise ValueError(msg)
    inp = StepInput.from_json(step.input)
    if outcome.plan_change.is_empty:
        project = db.get_one(ProjectRow, step.project_id)
        if inp.review_step_id is not None:
            raise_unplanned_review(manager, db, step, outcome.summary, declined=False)
        elif inp.breakdown:
            manager.note(db, empty_breakdown_note(project, step.id, outcome.summary))
        elif inp.owner_asked or inp.guidance:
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
