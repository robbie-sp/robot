"""The review as the owner reads it at the merge gate (design §5.9).

Everything here is read from the Task's own Step results and its answered
Steer Notes. The sections are fixed, so an empty one says so rather than
disappearing: a reviewer that checked nothing must not look like one that
found nothing.
"""

from typing import TYPE_CHECKING

from sqlalchemy import select

from core.inbox import NoteRow
from core.work import StepRow
from development.context import REVIEW_KINDS
from development.outcomes import ExecuteOutcome, ReviewRound

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from development.outcomes import Answer, Dropped, Finding, ReviewReport

NONE = "None."
# What defines how a change is reviewed: the repository's rules, and Development's
# lens agents, the Skills they and the coordinator load and the extension that
# runs them. Whole directories, so a Skill or lens added later is covered.
REVIEWER_PATHS = (
    "AGENTS.md",
    "apps/development/agents/",
    "apps/development/extensions/",
    "apps/development/skills/",
)


def reviewer_definitions(touched: list[str]) -> list[str]:
    """Return the paths in `touched` that define how changes are reviewed.

    The review that judged this change used none of them: it read the base
    branch's `AGENTS.md` and Core's own copy of the rest. A change to them
    applies only to later reviews, and the owner is the only check on it, so the
    Note names the paths rather than leaving them to be found in the diff.
    """
    return sorted(
        path
        for path in touched
        if any(
            path.startswith(defining) if defining.endswith("/") else path == defining
            for defining in REVIEWER_PATHS
        )
    )


def _rounds(db: Session, task_id: int) -> list[tuple[StepRow, ReviewRound]]:
    """Return each round of the Task's review, in Step order, with its outcome.

    A round is a Step that reviewed and reported a done outcome: a validate
    Step. The Step's own state is not the test: the Note is rendered while the
    round that asked for the merge is still being reacted to, so its row may
    not say `done` yet.
    """
    steps = db.scalars(
        select(StepRow)
        .where(StepRow.task_id == task_id, StepRow.kind.in_(REVIEW_KINDS))
        .order_by(StepRow.id)
    )
    reported = ((step, step.result) for step in steps if step.result)
    return [
        (step, outcome)
        for step, result in reported
        if (outcome := ReviewRound.model_validate(result)).status == "done"
    ]


def _answers(db: Session, task_id: int) -> dict[str, Answer]:
    """Every answer the Task's execute Steps gave, by the item it answers."""
    steps = db.scalars(
        select(StepRow)
        .where(StepRow.task_id == task_id, StepRow.kind == "execute")
        .order_by(StepRow.id)
    )
    return {
        answer.to: answer
        for step in steps
        if step.result
        for answer in ExecuteOutcome.model_validate(step.result).answers
    }


def _lines(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items) if items else NONE


def _ran_and_read(report: ReviewReport | None) -> list[tuple[str, str]]:
    if report is None:
        return [
            ("Ran", NONE),
            ("Read", NONE),
            ("Lenses", NONE),
            ("Not checked", "Unknown: the review reported nothing."),
            ("Risk", "Unknown."),
        ]
    return [
        ("Ran", _lines(report.ran)),
        ("Read", _lines(report.read)),
        ("Lenses", ", ".join(report.lenses) if report.lenses else NONE),
        ("Not checked", _lines(report.not_checked)),
        ("Risk", report.risk),
    ]


def _finding(round_number: int, finding: Finding, answer: Answer | None) -> str:
    answered = (
        "no answer yet"
        if answer is None
        else f"{answer.disposition}: {answer.evidence}"
    )
    return (
        f"- r{round_number} {finding.as_line()}\n"
        f"  evidence: {finding.evidence}\n"
        f"  → {answered}"
    )


def _dropped(round_number: int, dropped: Dropped) -> str:
    return (
        f"- r{round_number} {dropped.lens} · {dropped.path} claimed "
        f"{dropped.claim!r} — refuted: {dropped.reason}"
    )


def _steers(db: Session, task_id: int) -> str:
    """Return the Task's Steer Notes and the owner's replies, in the order raised."""
    notes = db.scalars(
        select(NoteRow)
        .where(NoteRow.task_id == task_id, NoteRow.kind == "question")
        .order_by(NoteRow.id)
    )
    raised = [note for note in notes if note.provenance.get("steer") == "flag"]
    return (
        "\n".join(
            f"- {note.title.removeprefix('Steer: ')}\n"
            f"  → owner: "
            + (
                "not answered yet"
                if note.answer is None
                else (note.answer.get("text") or note.answer.get("response", ""))
            )
            for note in raised
        )
        if raised
        else NONE
    )


def _reviewer_warning(touched: list[str] | None) -> list[tuple[str, str]]:
    """Return the section saying this change changes its own reviewer, if it does.

    Unlike the review's own sections, this one is absent when it has nothing to
    say: a warning that usually reads "None." is one the eye learns to skip.
    """
    if touched is None:
        return [
            (
                "⚠ Reviewer's own definitions",
                "Unknown: GitHub would not say which files this PR changes.",
            )
        ]
    defining = reviewer_definitions(touched)
    if not defining:
        return []
    return [
        (
            "⚠ Reviewer's own definitions",
            "This PR changes how reviews are done. The review above used none of "
            "these changes: it read the base branch's `AGENTS.md`, and the lens "
            "agents, Skills and extensions are Core's own copy. `AGENTS.md` "
            "applies after the merge; the rest after the merge and a Core "
            "update.\n\n" + _lines(defining),
        )
    ]


def review_body(db: Session, task_id: int, touched: list[str] | None) -> str:
    """Render the Task's whole review, as the owner reads it at the merge gate.

    `touched` are the paths the PR changes, or None where GitHub would not say.
    It has no default: a caller that did not ask and a GitHub that would not
    answer are different things, and only the second is worth a warning.
    """
    rounds = _rounds(db, task_id)
    if not rounds:
        return "**Validation**\n\nNo validate Step has reported."
    answers = _answers(db, task_id)
    _, latest = rounds[-1]
    verdict = latest.verdict or "no verdict"
    sections = [
        ("Validate (light)", f"{verdict.upper()} after {len(rounds)} round(s)"),
        *_ran_and_read(latest.report),
        (
            "Findings",
            "\n".join(
                _finding(number, finding, answers.get(finding.id))
                for number, (_, outcome) in enumerate(rounds, start=1)
                for finding in outcome.findings
            )
            or NONE,
        ),
        (
            "Deferred",
            _lines(
                [
                    f"r{number} {finding.as_line()} (for the Project review)"
                    for number, (_, outcome) in enumerate(rounds, start=1)
                    for finding in outcome.deferred
                ]
            ),
        ),
        (
            "Dropped",
            "\n".join(
                _dropped(number, dropped)
                for number, (_, outcome) in enumerate(rounds, start=1)
                for dropped in outcome.dropped
            )
            or NONE,
        ),
        ("Steer", _steers(db, task_id)),
        *_reviewer_warning(touched),
    ]
    return "\n\n".join(f"**{title}**\n\n{body}" for title, body in sections)
