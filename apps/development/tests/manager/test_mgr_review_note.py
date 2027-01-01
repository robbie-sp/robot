"""The merge Note's review, section by section (design §5.9).

Two golden bodies: one covering every section, and one empty pass. The
sections are fixed, so a review that checked nothing must not read like one
that found nothing.
"""

from manager_support import FULL_CHECK, execute_done, finding, report

from core.work import TaskRow
from development.manager.review_note import review_body, reviewer_definitions
from development.outcomes import (
    Answer,
    Dropped,
    Flag,
    ReviewReport,
    ValidateOutcome,
)

FULL = """\
**Validate (light)**

PASS after 2 round(s)

**Ran**

- platform/check: exit 0, 431 passed

**Read**

- Task 3 design (accepted v2)
- diff (5 files, +188 -9)

**Lenses**

intent, correctness, tests

**Not checked**

- security: no outside input touched

**Risk**

Low. Context only. Reversible by revert. No migration.

**Findings**

- r1 tests · tests/test_context.py:88 — Asserts the key exists, not its content.
  evidence: tests/test_context.py:88 asserts the key only
  → fixed: 4e1c2a0
- r1 correctness · development/context.py:140 — Rounds out of order when ids \
interleave.
  evidence: context.py:140 sorts by created_at
  → rejected: ordered by step id, see :131

**Deferred**

- r2 quality · context.py:150 — A near-duplicate of _render_items (for the \
Project review)

**Dropped**

- r2 architecture · context.py claimed 'crosses the app boundary' — refuted: \
the import is within the app

**Steer**

- The owner asked to cap the ledger at 3 rounds.
  → owner: Keep the cap; max rounds may rise."""

CLEAN_VERDICT = """\
**Validate (light)**

PASS after 1 round(s)

**Ran**

- platform/check: exit 0

**Read**

- the diff

**Lenses**

intent, correctness, tests

**Not checked**

None.

**Risk**

Low.

**Findings**

None.

**Deferred**

None.

**Dropped**

None.

**Steer**

None."""


def round_one():
    """Round 1: two findings, one of which execute later rejects."""
    return ValidateOutcome(
        check=FULL_CHECK,
        status="done",
        summary="Round 1",
        verdict="fail",
        findings=[
            finding(
                "Asserts the key exists, not its content.",
                finding_id="3:r1:1",
                path="tests/test_context.py",
                line=88,
            ).model_copy(
                update={"evidence": "tests/test_context.py:88 asserts the key only"}
            ),
            finding(
                "Rounds out of order when ids interleave.",
                finding_id="3:r1:2",
                path="development/context.py",
                line=140,
            ).model_copy(
                update={
                    "lens": "correctness",
                    "evidence": "context.py:140 sorts by created_at",
                }
            ),
        ],
        report=report(
            ran=["platform/check: exit 0, 431 passed"],
            read=["Task 3 design (accepted v2)", "diff (5 files, +188 -9)"],
            lenses=["intent", "correctness", "tests"],
            not_checked=["security: no outside input touched"],
            risk="Low. Context only. Reversible by revert. No migration.",
        ),
    )


def test_a_full_review_renders_every_section(dev):
    task_id, number = dev.task_validating()
    dev.finish_step(dev.latest_step(task_id).id, round_one())
    dev.drive()
    dev.finish_step(
        dev.latest_step(task_id).id,
        execute_done(
            number,
            answers=[
                Answer(to="3:r1:1", disposition="fixed", evidence="4e1c2a0"),
                Answer(
                    to="3:r1:2",
                    disposition="rejected",
                    evidence="ordered by step id, see :131",
                ),
            ],
        ),
    )
    dev.drive()
    dev.finish_step(
        dev.latest_step(task_id).id,
        ValidateOutcome(
            check=FULL_CHECK,
            status="done",
            summary="Round 2",
            verdict="pass",
            deferred=[
                finding(
                    "A near-duplicate of _render_items",
                    finding_id="3:r2:1",
                    path="context.py",
                    line=150,
                ).model_copy(update={"lens": "quality"})
            ],
            dropped=[
                Dropped(
                    lens="architecture",
                    path="context.py",
                    claim="crosses the app boundary",
                    reason="the import is within the app",
                )
            ],
            flags=[
                Flag(
                    what="The owner asked to cap the ledger at 3 rounds.",
                    why="Rounds beyond 2 cannot happen.",
                    suggestion="Keep the cap.",
                    steer=True,
                )
            ],
            report=report(
                ran=["platform/check: exit 0, 431 passed"],
                read=["Task 3 design (accepted v2)", "diff (5 files, +188 -9)"],
                lenses=["intent", "correctness", "tests"],
                not_checked=["security: no outside input touched"],
                risk="Low. Context only. Reversible by revert. No migration.",
            ),
        ),
    )
    dev.drive()
    steer = dev.open_note(kind="question", task_id=task_id)
    dev.answer(steer.id, "guidance", "Keep the cap; max rounds may rise.")
    dev.drive()

    with dev.tx() as db:
        body = review_body(db, task_id, [])

    assert body == FULL


def test_an_empty_pass_says_so_in_every_section(dev):
    task_id, _number = dev.task_validating()
    dev.finish_step(
        dev.latest_step(task_id).id,
        ValidateOutcome(
            check=FULL_CHECK,
            status="done",
            summary="Nothing to fix",
            verdict="pass",
            report=ReviewReport(
                ran=["platform/check: exit 0"],
                read=["the diff"],
                lenses=["intent", "correctness", "tests"],
                risk="Low.",
            ),
        ),
    )
    dev.drive()

    with dev.tx() as db:
        body = review_body(db, task_id, [])

    assert body == CLEAN_VERDICT


def test_a_task_with_no_reported_round_says_so(dev):
    task_id, _number = dev.task_validating()

    with dev.tx() as db:
        body = review_body(db, db.get_one(TaskRow, task_id).id, [])

    assert body == "**Validation**\n\nNo validate Step has reported."


WARNING = (
    "**⚠ Reviewer's own definitions**\n\n"
    "This PR changes how reviews are done. The review above used none of these "
    "changes: it read the base branch's `AGENTS.md`, and the lens agents, Skills "
    "and extensions are Core's own copy. `AGENTS.md` applies after the merge; "
    "the rest after the merge and a Core update."
)


def reviewed_body(dev, touched):
    """The Note's review of a passed Task whose PR changes `touched`."""
    task_id, _number = dev.task_validating()
    dev.finish_step(
        dev.latest_step(task_id).id,
        ValidateOutcome(
            check=FULL_CHECK,
            status="done",
            summary="Nothing to fix",
            verdict="pass",
            report=report(lenses=["intent"]),
        ),
    )
    dev.drive()
    with dev.tx() as db:
        return review_body(db, task_id, touched)


def test_a_pr_that_changes_the_reviewer_says_so(dev):
    """The owner is the check on a change to the review, so the Note names it."""
    body = reviewed_body(
        dev,
        [
            "apps/development/skills/giving-review/SKILL.md",
            "apps/development/agents/correctness.md",
            "AGENTS.md",
            "platform/AGENTS.md",
            ".pi/settings.json",
            ".agents/intent.md",
            "apps/development/extensions/package.json",
            "apps/development/development/steps.py",
        ],
    )

    # Named, in order, and nothing that does not define the review.
    assert body.endswith(
        f"{WARNING}\n\n"
        "- AGENTS.md\n"
        "- apps/development/agents/correctness.md\n"
        "- apps/development/extensions/package.json\n"
        "- apps/development/skills/giving-review/SKILL.md"
    )


def test_a_pr_of_project_pi_files_carries_no_reviewer_warning(dev):
    """An untrusted review reads neither, so there is nothing to warn about."""
    body = reviewed_body(
        dev, [".pi/settings.json", ".pi/agents/security.md", ".agents/intent.md"]
    )

    assert "Reviewer's own definitions" not in body


def test_an_ordinary_pr_carries_no_reviewer_warning(dev):
    """A warning that usually says nothing is one the eye learns to skip."""
    task_id, _number = dev.task_validating()
    dev.finish_step(
        dev.latest_step(task_id).id,
        ValidateOutcome(
            check=FULL_CHECK,
            status="done",
            summary="Nothing to fix",
            verdict="pass",
            report=report(lenses=["intent"]),
        ),
    )
    dev.drive()

    with dev.tx() as db:
        body = review_body(db, task_id, ["apps/development/development/steps.py"])

    assert "Reviewer's own definitions" not in body


def test_files_github_would_not_say_are_reported_not_assumed_safe(dev):
    task_id, _number = dev.task_validating()
    dev.finish_step(
        dev.latest_step(task_id).id,
        ValidateOutcome(
            check=FULL_CHECK,
            status="done",
            summary="Nothing to fix",
            verdict="pass",
            report=report(lenses=["intent"]),
        ),
    )
    dev.drive()

    with dev.tx() as db:
        body = review_body(db, task_id, None)

    assert "Unknown: GitHub would not say which files this PR changes." in body


def test_reviewer_definitions_picks_only_what_defines_the_review():
    assert reviewer_definitions(
        [
            "README.md",
            "apps/development/skills/security/SKILL.md",
            "platform/core/work/sessions/harness/pi.py",
            "apps/development/agents/intent.md",
            "AGENTS.md",
            "AGENTS.md.bak",
            ".pi/settings.json",
        ]
    ) == [
        "AGENTS.md",
        "apps/development/agents/intent.md",
        "apps/development/skills/security/SKILL.md",
    ]
