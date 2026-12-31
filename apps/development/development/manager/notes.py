"""The Notes the Manager raises, one builder per row of design § Notes."""

import re
import textwrap
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from core.client.requests import CoreRestartRequested
from core.inbox import NoteRaiseRequested, NoteRequest, NoteResponse, task_name
from development.manager.note_images import vet_images
from development.manager.plan_render import render_plan_change

if TYPE_CHECKING:
    from core.tools.github import PrMergeRequested, RemoteCheck
    from core.work import (
        ProjectPlanChangeRequested,
        ProjectRow,
        StepAcceptRequested,
        StepRow,
        TaskRow,
    )
    from development.base_checks import BaseChange
    from development.models import DevTaskRow
    from development.outcomes import Flag, Move, ProjectReviewOutcome

type Artifact = Literal["design", "plan"]

APPROVE = NoteResponse(id="approve", label="Approve")
# The response, of the gate `accept_project`, that completes the Project.
ACCEPT_AS_IS_ID = "accept_project"
NONE = "None."


def approve_merge(pr_number: int) -> NoteResponse:
    """Return the approve response, labelled with the PR it merges."""
    return NoteResponse(
        id="approve",
        label=f"Approve & merge PR #{pr_number}",
        starts=f"merging PR #{pr_number}",
    )


REQUEST_CHANGES = NoteResponse(
    id="request_changes", label="Request changes", takes_text=True
)
DECLINE = NoteResponse(id="decline", label="Decline", starts="the change is declined")
ABANDON_PROJECT = NoteResponse(
    id="abandon_project", label="Abandon project", starts="the Project is dropped"
)
PLAN_ANOTHER_ROUND = NoteResponse(
    id="approve",
    label="Approve: plan another round",
    starts="the plan Step plans the recommendations",
)
ACCEPT_AS_IS = NoteResponse(
    id=ACCEPT_AS_IS_ID,
    label="Accept the Project as it is",
    starts="the Project is marked done",
)
ABANDON_TASK = NoteResponse(
    id="abandon_task", label="Abandon task", starts="the Task is dropped"
)
ANSWER = NoteResponse(id="answer", label="Answer", takes_text=True)
RETRY = NoteResponse(id="retry", label="Retry", starts="the failed work runs again")
GUIDANCE = NoteResponse(
    id="guidance",
    label="Reply with guidance",
    takes_text=True,
    starts="the work carries on with your guidance",
)


def retry(starts: str) -> NoteResponse:
    """Return `RETRY` saying what this Note's retry starts; the id is unchanged."""
    return RETRY.model_copy(update={"starts": starts})


def guidance(starts: str) -> NoteResponse:
    """Return `GUIDANCE` saying what this Note's guidance starts."""
    return GUIDANCE.model_copy(update={"starts": starts})


def _sentence(text: str) -> str:
    return text[:1].upper() + text[1:]


RESTART_NOW = NoteResponse(
    id="restart_now",
    label="Restart now",
    starts="Core restarts and interrupts running Sessions",
    request=NoteRequest.of(CoreRestartRequested(mode="now")),
)
RESTART_WHEN_IDLE = NoteResponse(
    id="restart_when_idle",
    label="Restart when idle",
    starts="Core restarts once no Session is running",
    request=NoteRequest.of(CoreRestartRequested(mode="when_idle")),
)
LATER = NoteResponse(id="later", label="Later", starts="nothing; Core keeps running")
ACKNOWLEDGE = NoteResponse(id="acknowledge", label="Acknowledge")
RESPOND = NoteResponse(id="respond", label="Reply", takes_text=True)
DO_IT = NoteResponse(id="do_it", label="Do it", starts="the recommended move")
SOMETHING_ELSE = NoteResponse(
    id="something_else",
    label="Something else",
    takes_text=True,
    starts="the Manager acts on your words",
)
RUN_AGAIN = NoteResponse(
    id="run_again", label="Run it again", starts="the Manager decides again"
)
GO_TO_MERGE = NoteResponse(
    id="go_to_merge",
    label="Go to the merge request",
    starts="the PR's merge is requested",
)
DISMISS_ALL = NoteResponse(
    id="dismiss_all",
    label="Dismiss every comment",
    starts="the PR's comments are dismissed",
)
ACCEPT = NoteResponse(id="accept", label="Accept suggestion")
DISMISS = NoteResponse(id="dismiss", label="Dismiss")
# The owner text a flag's plan Step reads when the owner accepts the flag.
ACCEPTED = "Accepted: act on the flag's suggestion."


def _provenance(**ids: int | str | None) -> dict[str, str]:
    return {key: str(value) for key, value in ids.items() if value is not None}


def project_plan_note(
    project: ProjectRow,
    tasks: list[TaskRow],
    request_id: int,
    request: ProjectPlanChangeRequested,
) -> NoteRaiseRequested:
    """Review a Project plan: a new Project's breakdown, or a change."""
    heading = "Proposed breakdown" if request.breakdown else "Proposed change"
    if request.breakdown:
        title = "Proposed plan"
        why = "The plan Step finished and waits for your approval."
        approve = "the Tasks are created"
        decline = ABANDON_PROJECT.model_copy(
            update={"starts": "the Project is dropped"}
        )
    else:
        title = "Proposed plan change"
        why = "The Project's plan needs your approval to change."
        approve = "the change is applied"
        decline = DECLINE.model_copy(
            update={"starts": "the change is dropped and the plan stays as it was"}
        )
    return NoteRaiseRequested(
        kind="review",
        title=title,
        why=why,
        body_md=(
            f"{request.summary}\n\n**{heading}**\n\n"
            f"{render_plan_change(tasks, request.change)}"
        ),
        responses=[
            APPROVE.model_copy(update={"starts": approve}),
            REQUEST_CHANGES.model_copy(
                update={"starts": "the plan Step runs again with your text"}
            ),
            decline,
        ],
        provenance=_provenance(
            project_id=project.id, step_id=request.step_id, request_id=request_id
        ),
        project_id=project.id,
        request_id=request_id,
    )


@dataclass(frozen=True)
class _Wording:
    """Development's words for one Review: what it is, why it is raised, what starts."""

    what: str
    why: str
    approve_starts: str
    changes_starts: str


# One row per artifact the owner reviews; `review_note` is the only reader.
WORDING: dict[Artifact, _Wording] = {
    "design": _Wording(
        what="design",
        why="the design Step finished and waits for your approval.",
        approve_starts="the plan Step",
        changes_starts="the design Step runs again with your text",
    ),
    "plan": _Wording(
        what="plan",
        why="the plan Step finished and waits for your approval.",
        approve_starts="the execute Step",
        changes_starts="the plan Step runs again with your text",
    ),
}


def review_note(  # noqa: PLR0913, PLR0917
    artifact: Artifact,
    project: ProjectRow,
    task: TaskRow | None,
    request_id: int,
    request: StepAcceptRequested,
    body_md: str,
) -> NoteRaiseRequested:
    """Review a design or a plan awaiting the owner.

    One builder for both: the headline, the why line and what each button
    starts come from `WORDING`. `body_md` is the document or verdict text; the
    header Core builds carries the links. A Task's Note is abandoned by
    dropping the Task, a Project's by dropping the Project.
    """
    wording = WORDING[artifact]
    owner = "Project" if task is None else "Task"
    subject = project.title if task is None else task.title
    abandon = ABANDON_PROJECT if task is None else ABANDON_TASK
    return NoteRaiseRequested(
        kind="review",
        title=f"{owner} {wording.what}: {subject}",
        why=f"{owner} {wording.what}: {wording.why}",
        body_md=f"{request.summary}\n\n{body_md}",
        responses=[
            APPROVE.model_copy(update={"starts": wording.approve_starts}),
            REQUEST_CHANGES.model_copy(update={"starts": wording.changes_starts}),
            abandon.model_copy(update={"starts": f"the {owner} is dropped"}),
        ],
        provenance=_provenance(
            project_id=project.id,
            task_id=None if task is None else task.id,
            step_id=request.step_id,
            request_id=request_id,
        ),
        project_id=project.id,
        task_id=None if task is None else task.id,
        request_id=request_id,
        step_id=request.step_id,
    )


def project_review_note(
    project: ProjectRow,
    request_id: int,
    request: StepAcceptRequested,
    outcome: ProjectReviewOutcome,
    round_: int,
) -> NoteRaiseRequested:
    """Review a Project review awaiting the owner's decision.

    The body is the round, the verdict on the design, the summary, the full
    check it rests on, the observations and the recommendations. Approving
    plans the recommendations, or completes the Project when there are none and
    the verdict is a pass. From the second round with recommendations the owner
    may also accept the Project as it is.
    """
    check = outcome.check
    recommendations = outcome.all_recommendations()
    lines = [
        f"**Round {round_}.** **Verdict on the design:** {outcome.verdict}",
        "",
        request.summary,
        "",
    ]
    if check is not None:
        lines += [
            f"**Check:** `{check.command}` exited {check.exit_code}: {check.summary}",
            "",
        ]
    if outcome.observations:
        lines += ["**Observations**", "", *(f"- {o}" for o in outcome.observations), ""]
    lines += ["**Recommendations**", ""]
    if recommendations:
        lines += [f"- [{r.id}] {r.as_line()}" for r in recommendations]
    else:
        lines.append(NONE)
    again = round_ > 1 and bool(recommendations)
    return NoteRaiseRequested(
        kind="review",
        title=f"Project review: {project.title}",
        why="Project review: the review Step finished and waits for your decision.",
        body_md="\n".join(lines),
        responses=[
            PLAN_ANOTHER_ROUND if again else APPROVE,
            REQUEST_CHANGES,
            *([ACCEPT_AS_IS] if again else []),
            ABANDON_PROJECT,
        ],
        provenance=_provenance(
            project_id=project.id, step_id=request.step_id, request_id=request_id
        ),
        project_id=project.id,
        request_id=request_id,
        step_id=request.step_id,
    )


def review_unplanned_note(
    project: ProjectRow, step_id: int, summary: str, *, declined: bool
) -> NoteRaiseRequested:
    """Decide what follows a Project review whose recommendations became no Task.

    Until it is answered the Project waits. Guidance reruns the plan Step
    (`step_id`) with it.
    """
    why = (
        "You declined the plan for the review's recommendations."
        if declined
        else "The plan Step found nothing in the review's recommendations to plan."
    )
    return NoteRaiseRequested(
        kind="decide",
        title="No Tasks from the review",
        why=why,
        body_md=(
            "Accept the Project as it is, give guidance for another plan, or "
            f"abandon the Project.\n\n{summary}"
        ),
        responses=[
            ACCEPT_AS_IS,
            guidance("the plan Step runs again with your text"),
            ABANDON_PROJECT,
        ],
        priority="high",
        provenance=_provenance(project_id=project.id, step_id=step_id),
        project_id=project.id,
    )


# What a pinned PR changes, by whether it touches `platform/` and an app's manifest.
_PINNED_CHANGES: dict[tuple[bool, bool], str | None] = {
    (False, False): None,
    (True, False): "Core itself",
    (False, True): (
        "an app's manifest, where its Policy, capabilities and Manager are declared"
    ),
    (True, True): "Core itself and an app's manifest",
}


def _pinned_reason(request: PrMergeRequested) -> str:
    """Return the merge Note's last paragraph for a pinned PR, else nothing."""
    changes = _PINNED_CHANGES[request.touches_platform, request.touches_manifest]
    if changes is None:
        return ""
    return (
        f"\n\nThis PR changes {changes}, so it waits for you even if you have "
        "trusted merges."
    )


def pr_note(  # noqa: PLR0913, PLR0917
    task: TaskRow,
    dev_task: DevTaskRow,
    request_id: int,
    request: PrMergeRequested,
    review: str,
    description: str | None,
    design_version: int | None,
    *,
    passed: bool,
) -> NoteRaiseRequested:
    """Review a PR awaiting approval: the description, the review and the links.

    `review` is the Task's review as `review_note.review_body` renders it.
    `description` is the PR's description, `None` where GitHub would not give
    it. `design_version` is the accepted Task design's version, `None` for a
    Task with none. Only screenshots published to `visual-record` stay images.
    `passed` is the validate verdict; the owner may ask to merge a failed one.
    """
    if dev_task.pr_url is None:
        msg = f"task {task.id} has no PR url"
        raise ValueError(msg)
    if description is None:
        shown = "Unknown: GitHub would not say."
    else:
        shown = vet_images(description, request.repo).strip() or "None."
    design = (
        "No accepted design"
        if design_version is None
        else f"accepted Task design v{design_version} · #/tasks/{task.id}"
    )
    verdict = (
        "Validate passed and checks are green"
        if passed
        else "Validate did not pass and you chose to go to the merge request. "
        "Checks are green"
    )
    return NoteRaiseRequested(
        kind="review",
        title=f"PR #{request.pr_number} is ready to merge",
        why=f"{verdict}; the PR waits for your approval to merge.",
        body_md=(
            f"**Summary**\n\n{request.summary}\n\n"
            f"**Description**\n\n{shown}\n\n{review}\n\n"
            f"**Links**\n\n- Design: {design}\n"
            f"- Diff: {dev_task.pr_url}/files{_pinned_reason(request)}"
        ),
        responses=[
            approve_merge(request.pr_number),
            REQUEST_CHANGES.model_copy(
                update={"starts": "the execute Step runs again with your text"}
            ),
            ABANDON_TASK.model_copy(
                update={"starts": "the Task is dropped and its PR closed"}
            ),
        ],
        provenance=_provenance(
            project_id=task.project_id,
            task_id=task.id,
            request_id=request_id,
            pr=request.pr_number,
        ),
        project_id=task.project_id,
        task_id=task.id,
        request_id=request_id,
    )


def steer_note(
    project: ProjectRow,
    task: TaskRow | None,
    step: StepRow,
    summary: str,
    question: str,
) -> NoteRaiseRequested:
    """Ask the owner a Session's question, with what it had done when it stopped."""
    return NoteRaiseRequested(
        kind="question",
        title=f"A question about the {step.kind} Step",
        why=f"The {step.kind} Step stopped because only you can answer this.",
        body_md=f"**Done so far**\n\n{summary}\n\n**Question**\n\n{question}",
        responses=[
            ANSWER.model_copy(
                update={"starts": f"the {step.kind} Step carries on with your answer"}
            )
        ],
        priority="high",
        provenance=_provenance(
            project_id=project.id,
            task_id=None if task is None else task.id,
            step_id=step.id,
        ),
        project_id=project.id,
        task_id=None if task is None else task.id,
    )


FLAG_HEADLINE_MAX = 80


def _flag_headline(flag: Flag) -> str:
    """Return the first sentence of what the flag found, cut at a word if long.

    It titles the Note, so the title says what was found. A Project or Task
    title would go stale when the plan renames it, and the client shows the
    current one beside the Note.
    """
    sentence = re.split(r"(?<=[.!?])\s", flag.what.strip(), maxsplit=1)[0]
    if len(sentence) <= FLAG_HEADLINE_MAX:
        return sentence
    cut = sentence[: FLAG_HEADLINE_MAX + 1].rsplit(" ", 1)[0]
    return f"{cut[:FLAG_HEADLINE_MAX].rstrip()}…"


def _flag_body(step: StepRow, flag: Flag) -> str:
    owner = "Project" if step.task_id is None else "Task"
    return (
        f"Raised by the {owner}'s {step.kind} Step.\n\n"
        f"{flag.what}\n\n**Why it matters**\n\n{flag.why}\n\n"
        f"**Suggestion**\n\n{flag.suggestion}\n\n"
    )


def beyond_flag_note(step: StepRow, flag: Flag) -> NoteRaiseRequested:
    """Tell the owner of a finding beyond a Step's scope; it asks for no steer.

    The Note stays open until answered, which is what an open flag is.
    Accepting or replying starts a Project plan Step
    (`projects.flag_response`); dismissing changes nothing.
    """
    return NoteRaiseRequested(
        kind="info",
        title=_flag_headline(flag),
        why=f"The {step.kind} Step found something outside its Task.",
        body_md=(
            _flag_body(step, flag)
            + f"**{ACCEPT.label}** asks a Project plan Step to act on the "
            f"suggestion. **{RESPOND.label}** sends it your own answer instead. "
            f"**{DISMISS.label}** closes the flag and changes nothing."
        ),
        responses=[ACCEPT, RESPOND, DISMISS],
        priority="low",
        provenance=_provenance(
            project_id=step.project_id,
            task_id=step.task_id,
            step_id=step.id,
            flag="beyond",
        ),
        project_id=step.project_id,
        task_id=step.task_id,
    )


def steer_flag_note(step: StepRow, flag: Flag) -> NoteRaiseRequested:
    """Tell the owner what a review Step wants steered, without stopping it.

    A blocking question is `steer_note`: the Step ends `needs_input` and waits.
    This one is raised as the Step ends, the Task carries on, and the owner's
    guidance reaches its later Steps as owner direction. A Project Step has no
    Task, so its guidance waits for the Project's next design or plan Step.
    """
    if step.task_id is None:
        owner = "Project"
        promise = (
            "your reply starts nothing itself, and reaches the Project's next "
            "design or plan Step"
        )
        starts = "nothing; your words reach this Project's next design or plan Step"
    else:
        owner = "Task"
        promise = "your reply reaches its next Step"
        starts = "your words reach the next Step of this Task"
    return NoteRaiseRequested(
        kind="question",
        title=_flag_headline(flag),
        why=(
            f"The {step.kind} Step found something to steer. "
            f"The {owner} carries on either way."
        ),
        body_md=(
            _flag_body(step, flag) + f"The {owner} carries on either way; {promise}."
        ),
        responses=[
            guidance(starts),
            ACKNOWLEDGE.model_copy(
                update={"starts": f"nothing; the {owner} carries on"}
            ),
        ],
        provenance=_provenance(
            project_id=step.project_id,
            task_id=step.task_id,
            step_id=step.id,
            steer="flag",
        ),
        project_id=step.project_id,
        task_id=step.task_id,
    )


def answered_steer(body_md: str, reply: str) -> str:
    """Return the owner's reply with the flag its `steer_flag_note` was about.

    `body_md` is the Note's body. Its last paragraph tells the owner what a reply
    does, so it is left out. The flag is indented and named as a Step's words, so
    it does not read as the owner's.
    """
    flag, _, _ = body_md.rpartition("\n\n")
    return (
        f"The owner's reply: {reply}\n\n"
        "The flag it answers, in a Step's words:\n\n" + textwrap.indent(flag, "  ")
    )


def failure_note(
    project: ProjectRow, task: TaskRow | None, step: StepRow, error: str
) -> NoteRaiseRequested:
    """Decide what to do about a Step that failed twice."""
    kind = step.kind
    abandon = ABANDON_PROJECT if task is None else ABANDON_TASK
    owner = "Project" if task is None else "Task"
    return NoteRaiseRequested(
        kind="decide",
        title=f"The {kind} Step failed twice",
        why=(
            "It failed on the same work two times in a row, so it has stopped trying."
        ),
        body_md=f"Last error:\n\n{error}",
        responses=[
            retry(f"the {kind} Step runs again"),
            abandon.model_copy(update={"starts": f"the {owner} is dropped"}),
            guidance(f"the {kind} Step runs again with your text"),
        ],
        priority="high",
        provenance=_provenance(
            project_id=project.id,
            task_id=None if task is None else task.id,
            step_id=step.id,
        ),
        project_id=project.id,
        task_id=None if task is None else task.id,
    )


def empty_breakdown_note(
    project: ProjectRow, step_id: int, summary: str
) -> NoteRaiseRequested:
    """Decide what to do when a new Project's breakdown proposes no Tasks.

    Until it is answered the Project waits.
    """
    return NoteRaiseRequested(
        kind="decide",
        title="The plan has no Tasks",
        why=(
            "The plan Step finished with nothing to build, so the Project cannot start."
        ),
        body_md=(
            f"The plan proposed no Tasks. Run it again, or abandon the Project."
            f"\n\n{summary}"
        ),
        responses=[retry("the plan Step runs again"), ABANDON_PROJECT],
        priority="high",
        provenance=_provenance(project_id=project.id, step_id=step_id),
        project_id=project.id,
    )


def github_failure_note(task: TaskRow, step_id: int, error: str) -> NoteRaiseRequested:
    """Decide what to do when GitHub failed while requesting a Task's merge.

    Retry reruns the Step whose result led to the merge request.
    """
    return NoteRaiseRequested(
        kind="decide",
        title="Could not ask for the merge",
        why="GitHub did not answer while the merge was being requested.",
        body_md=f"Requesting the merge failed while reading GitHub:\n\n{error}",
        responses=[retry("the merge request is made again"), ABANDON_TASK],
        priority="high",
        provenance=_provenance(
            project_id=task.project_id, task_id=task.id, step_id=step_id
        ),
        project_id=task.project_id,
        task_id=task.id,
    )


def checks_failing_note(
    task: TaskRow, step_id: int, failing: list[RemoteCheck]
) -> NoteRaiseRequested:
    """Decide what to do when checks still fail after execute answered them.

    Guidance reruns execute Step `step_id`, the one that answered them, with it.
    """
    checks = "\n".join(f"- [{check.name}]({check.url})" for check in failing)
    return NoteRaiseRequested(
        kind="decide",
        title="Checks on the PR are failing",
        why=(
            "GitHub's checks still fail on the PR after the execute Step tried to fix "
            "them, so the merge is not requested. Validate reviews the change and "
            "does not run these checks, so it can pass while they fail."
        ),
        body_md=f"These checks on the PR still fail:\n\n{checks}",
        responses=[
            guidance("the execute Step runs again with your text"),
            ABANDON_TASK,
        ],
        priority="high",
        provenance=_provenance(
            project_id=task.project_id, task_id=task.id, step_id=step_id
        ),
        project_id=task.project_id,
        task_id=task.id,
    )


def stack_failure_note(task: TaskRow, error: str, stack: str) -> NoteRaiseRequested:
    """Decide what to do when GitHub or git failed while restacking a Task.

    `stack` is what Retry redoes: `restack`, the rebase, or `retarget`, moving
    the pull request to the base branch after a rebase that pushed.
    """
    moving = stack == "retarget"
    return NoteRaiseRequested(
        kind="decide",
        title=(
            "Could not move the PR to the base branch"
            if moving
            else "Could not rebase the Task"
        ),
        why=(
            "The Task is built on another Task's branch and GitHub or git failed "
            "while updating it."
        ),
        body_md=(f"Updating {task_name(task.title, task.id)} failed:\n\n{error}"),
        responses=[
            retry("the PR is moved again" if moving else "the rebase runs again"),
            ABANDON_TASK,
        ],
        priority="high",
        provenance=_provenance(
            project_id=task.project_id, task_id=task.id, stack=stack
        ),
        project_id=task.project_id,
        task_id=task.id,
    )


def rebased_unchecked_note(task: TaskRow, pr_number: int) -> NoteRaiseRequested:
    """Tell the owner a PR was rebased on its way to merging, and nothing checked it."""
    return info_note(
        f"PR #{pr_number} was rebased and has no checks",
        "The base branch had moved on when the PR was to be merged, so Core rebased "
        "the PR onto it. GitHub had no check of the PR before that, so none is awaited "
        "and nothing says that the two work together. An approval from before the "
        "rebase does not cover it.",
        project_id=task.project_id,
        task_id=task.id,
    )


def closed_with_base_note(task: TaskRow, pr_number: int) -> NoteRaiseRequested:
    """Decide what to do about a PR that GitHub closed with its base branch."""
    return _reopen_note(
        task,
        title=f"PR #{pr_number} was closed when its base branch was deleted",
        why="GitHub closed the PR on its own, so the Task waits for you.",
        body_md=(
            f"The PR of {task_name(task.title, task.id)} was based on another "
            "branch. That branch was deleted, usually because its own PR merged, "
            "and GitHub closed this one with it. The Task's branch and commits are "
            "untouched."
        ),
    )


def reopen_failure_note(
    task: TaskRow, pr_number: int, error: str
) -> NoteRaiseRequested:
    """Decide what to do when GitHub would not reopen a PR closed with its base."""
    return _reopen_note(
        task,
        title=f"Could not reopen PR #{pr_number}",
        why="The PR was closed when its base branch was deleted, and still is.",
        body_md=(
            f"Reopening the PR of {task_name(task.title, task.id)} failed:\n\n"
            f"{error}\n\nGitHub never reopens a PR whose branch was force-pushed "
            "while it was closed. If that happened here, retrying cannot work: the "
            "commits are on the Task's branch, and need a PR of their own."
        ),
    )


def _reopen_note(
    task: TaskRow, *, title: str, why: str, body_md: str
) -> NoteRaiseRequested:
    return NoteRaiseRequested(
        kind="decide",
        title=title,
        why=why,
        body_md=body_md,
        responses=[
            retry("the PR is reopened and the Task goes on to its merge"),
            ABANDON_TASK,
        ],
        priority="high",
        provenance=_provenance(
            project_id=task.project_id, task_id=task.id, stack="reopen"
        ),
        project_id=task.project_id,
        task_id=task.id,
    )


ACTION_TITLES = {
    "execute": "execute again",
    "plan": "revisit the plan",
    "design": "revisit the design",
    "review": "review the Project",
    "answer": "answer the question",
    "dismiss_items": "dismiss comments",
    "rebase": "rebase onto the base branch",
    "replan": "rebase and re-plan",
    "none": "nothing to do",
}


ACTION_VERBS = {
    "execute": "the execute Step runs again",
    "plan": "the plan Step runs again",
    "design": "the design Step runs again",
    "review": "the Project is reviewed",
    "answer": "the question is answered",
    "dismiss_items": "the PR's comments are dismissed",
    "rebase": "the Task is rebased onto the base branch",
    "replan": "the Task is rebased without that work, then planned again",
    "none": "nothing",
}
# Why the owner sees a recommendation, by the situation that raised it.
FORK_WHY = {
    "stop": "A Step stopped and the Manager has a recommendation.",
    "rounds": "Review rounds on this Task did not settle.",
    "comments": "Review comments on the PR are waiting.",
    "beneath": "The Task this one was built on was abandoned.",
    "flag": "The Manager has a recommendation about a flag.",
    "owner_note": "The Manager has a recommendation for what you raised.",
    "idle": "Nothing is running; the Manager has a next move.",
}
DEFAULT_WHY = "The Manager has a recommendation."


def alternative_id(index: int) -> str:
    """Return the response id of the `index`th alternative a Manager offered."""
    return f"alternative_{index}"


def _recommended(move: Move) -> list[str]:
    lines = []
    if move.guidance:
        lines += [f"**Guidance**\n\n{move.guidance}"]
    if move.answer:
        lines += [f"**Answer**\n\n{move.answer}\n\nSource: {move.source}"]
    if move.item_ids:
        lines += ["**Comments**\n\n" + ", ".join(f"[{i}]" for i in move.item_ids)]
    return lines


def recommendation_note(  # noqa: PLR0913, PLR0917
    project: ProjectRow,
    task: TaskRow | None,
    manage_step_id: int,
    fork: str,
    move: Move,
    fork_responses: list[NoteResponse],
    extra: dict[str, str | int],
) -> NoteRaiseRequested:
    """Ask the owner to approve the Manager's one recommended move.

    "Do it" applies it. Each alternative and "Something else" goes back to the
    Manager as the owner's words, since code cannot apply free text. A `none`
    move offers no "Do it": only the fork's own responses and the free text.
    `extra` is what code needs to apply the move later, kept as provenance.
    """
    parts = [move.reason, *_recommended(move)]
    if move.alternatives:
        parts.append(
            "**Alternatives**\n\n" + "\n".join(f"- {a}" for a in move.alternatives)
        )
    alternatives = [
        NoteResponse(
            id=alternative_id(i),
            label=text,
            starts="the Manager acts on this alternative",
        )
        for i, text in enumerate(move.alternatives)
    ]
    responses = [
        *(
            []
            if move.action == "none"
            else [
                DO_IT.model_copy(
                    update={
                        "starts": ACTION_VERBS.get(
                            move.action, "the Manager acts on it"
                        )
                    }
                )
            ]
        ),
        *alternatives,
        *fork_responses,
        SOMETHING_ELSE,
    ]
    return NoteRaiseRequested(
        kind="decide",
        title=_sentence(ACTION_TITLES[move.action]),
        why=FORK_WHY.get(fork, DEFAULT_WHY),
        body_md="\n\n".join(parts),
        responses=responses,
        priority="high",
        provenance=_provenance(
            project_id=project.id,
            task_id=None if task is None else task.id,
            manage_step_id=manage_step_id,
            fork=fork,
            **extra,
        ),
        project_id=project.id,
        task_id=None if task is None else task.id,
    )


def unavailable_note(
    project: ProjectRow,
    task: TaskRow | None,
    fork: str,
    cause: str,
    manage_input: str,
) -> NoteRaiseRequested:
    """Say the Manager could not judge a fork; the owner runs it again or abandons."""
    return NoteRaiseRequested(
        kind="decide",
        title="The Manager could not decide",
        why="A Manager Step could not decide what to do next, so the work is waiting.",
        body_md=f"Nothing was decided and the work waits. Cause:\n\n{cause}",
        responses=[RUN_AGAIN, ABANDON_PROJECT if task is None else ABANDON_TASK],
        priority="high",
        provenance=_provenance(
            project_id=project.id,
            task_id=None if task is None else task.id,
            manage_input=manage_input,
            fork=fork,
        ),
        project_id=project.id,
        task_id=None if task is None else task.id,
    )


def restart_note(task: TaskRow, running: list[str]) -> NoteRaiseRequested:
    """Decide when to restart Core after a merge changed it.

    `running` describes each Session running as the Note is raised.
    """
    sessions = (
        "**Running Sessions** (Restart now interrupts them; Restart when idle "
        "starts no more Steps and restarts once they end):\n\n"
        + "\n".join(f"- {session}" for session in running)
        if running
        else "No Sessions are running."
    )
    return NoteRaiseRequested(
        kind="decide",
        title="Core changed: restart?",
        why="A merged Task changed Core itself, so the running copy is out of date.",
        body_md=(
            f"Merging {task_name(task.title, task.id)} changed Core. "
            f"Restart to run the new code.\n\n{sessions}"
        ),
        responses=[RESTART_NOW, RESTART_WHEN_IDLE, LATER],
        provenance=_provenance(project_id=task.project_id, task_id=task.id),
        project_id=task.project_id,
        task_id=task.id,
    )


def info_note(
    title: str,
    body_md: str,
    *,
    project_id: int | None = None,
    task_id: int | None = None,
) -> NoteRaiseRequested:
    """Tell the owner something: merged, abandoned, complete, no plan change."""
    return NoteRaiseRequested(
        kind="info",
        title=title,
        body_md=body_md,
        responses=[ACKNOWLEDGE],
        priority="low",
        provenance=_provenance(project_id=project_id, task_id=task_id),
        project_id=project_id,
        task_id=task_id,
    )


def base_red_note(
    change: BaseChange, failed: str, projects: list[ProjectRow]
) -> NoteRaiseRequested:
    """Say why a repository paused; high priority, as the owner has to act.

    `failed` links each check that failed on the base branch.
    """
    titles = ", ".join(project.title for project in projects)
    note = info_note(
        f"Main is red: {change.repo}",
        f"`{change.branch}` at `{change.sha[:7]}` fails: {failed}\n\n"
        f"No execute Step starts and no merge is requested for: {titles}.\n\n"
        f"Fix {change.branch}, or rerun the failed check, on GitHub.",
    )
    return note.model_copy(update={"priority": "high"})


def base_green_note(
    repo: str,
    executing: list[TaskRow],
    merging: list[TaskRow],
    paused: list[ProjectRow],
) -> NoteRaiseRequested:
    """List what resumed on a repository, and what the owner's pause still holds."""
    lines = [
        f"{label}: {', '.join(names)}"
        for label, names in (
            ("Execute Steps resumed", [task_name(t.title, t.id) for t in executing]),
            ("Merges resumed", [task_name(t.title, t.id) for t in merging]),
            ("Still paused by you", [project.title for project in paused]),
        )
        if names
    ]
    return info_note(
        f"Main is green: {repo}", "\n\n".join(lines) or "Nothing was waiting."
    )
