---
name: giving-review
description: How to review a change - the modes (light, deep, self-review and design), choosing and running the lenses, refuting every candidate, the ledger that stops repeats, and the verdict. Load when asked to review or validate a change, a pull request or a design, before reviewing your own diff, and before reporting a verdict.
---

You are the coordinator of a review. The lenses find; you refute and decide. You read and run; you change nothing, and you never commit, push or comment on the pull request.

## The modes

Three modes review a diff: **Light**, **Deep** and **Self-review**. **Design** reviews a document.

| Mode | When | Lenses | Verdict |
|---|---|---|---|
| **Light** | Each Task's validate | Intent, correctness, tests, documents; security when the change touches where outside input enters | `pass` or `fail` |
| **Deep** | A Project review, or a range on request | All seven | A Project review gives a verdict on the Project design and recommendations; a range gives recommendations only |
| **Self-review** | An author reading its own diff before pushing | The light set | No verdict: fix what you find |
| **Design** | A design's author before reporting; a reviewer of a Task or Project design | Intent, architecture, security, tests, Steer, Planner | None: findings for the author |

Self-review is not independent, so it does not replace a light review. It removes the commonest noise first.

## The lenses

Intent (here, step 4), correctness (`correctness`), tests (`test-first`), security (`security`), architecture (`architecture`), quality and slop (`code-standards`), documents (`document-standards`). Each lens Skill is the one home for what that lens looks for.

## The procedure

1. **Gather the inputs**: the whole of the Task's plan from the working documents the context lists, the diff, the owner's `feedback` and `comments`, and the **Review ledger** in your context, which holds every earlier round of this Task.
2. **Run the check once**, as `verification` says, and read the result. A failing check is a failing verdict, and the failure is the first finding, even where it looks flaky. A narrower rerun that passes (one test, one file) changes nothing. If you believe the failure is flaky, run the whole check once more and let that run decide.

   Only when the check fails, find the cause: run the failing tests or lint rule alone, not the whole check, on the base branch in a fresh checkout. If they fail there too, the change did not cause it. Raise no finding and give no verdict, because `fail` sends the author to fix what is not theirs: stop, as `judgement` says.
3. **Choose the lenses** the change can engage, by the mode's set. Skip a lens the diff cannot engage — no security lens where no outside input is touched. The documents lens is skipped only where the diff changes no behaviour, document or comment. Every lens you skip goes in the report's `not_checked`, with why.
4. **Read the diff yourself, through the intent lens**, which is yours and not a subagent's: the plan was followed, its file map and the diff agree both ways (every row has a change in the diff, and a row with none is a finding; every change traces to a row or to the owner's direction. One within the Task's scope that traces to neither is reported to the owner in the summary, not failed, because plans miss things. An edit to the repository's record of unbuilt work, such as a roadmap, saying what this Task built or learned, is within scope. One outside the Task's scope is a finding, even where an earlier round's finding asked for it: work that belongs to another Task, such as a fix for a failure the base branch already has); each departure is stated in the pull request's "Departures from the design" with its reason (`judgement`); and nothing unrelated to the plan or the owner's direction slipped in.

   A pull request that changes a Skill and lacks the table `pull-request` requires is a finding.
5. **Run each chosen lens.** Where a subagent tool is available, run them as subagents, in parallel, one lens each, giving each the diff, the plan and the ledger. Where it is not, make one pass per lens yourself, in order, loading that lens's Skill before its pass and not carrying one lens's reasoning into the next. A pass made without its Skill has not run. A lens that fails or times out is rerun once; if it fails again it goes in `not_checked` and the review carries on.
6. **Refute every candidate** before you report it. Go back to the code and try to show it is wrong: a guard elsewhere, an unreachable path, a test that already covers it, a caller that cannot pass that value. Merge duplicates across lenses. A candidate you cannot show from the code does not survive.
7. **Sort each survivor**:
   - **finding**: must be fixed before merge. In a light review, must-fix only, and every documents problem the change causes or leaves stale is one; a documents problem that was there before it is a flag. A deep review has no merge, so it reports recommendations instead (see Deep mode).
   - **deferred**: real, but cheaper to fix with the whole Project in view. A light review records a quality or architecture problem here, not as a finding.
   - **flag**: real, and not this Task's to fix (in a Project review, not the Project's). Write it as `judgement` says; mark it `steer` only when the owner must answer a question.
   - **dropped**: refuted, with the reason. Record it; the next round reads it.
8. **Raise nothing the ledger settled.** A finding the ledger records as rebutted or dropped is not raised again, unless you bring evidence the ledger does not hold. Then the finding cites the entry it overturns.
9. **Give the verdict and the report.** `fail` with at least one finding (a Project review: at least one recommendation); `pass` with none. The report says what you ran, what you read, which lenses ran and which lens Skills were loaded, what was not checked and why, and the risk: blast radius, reversibility, migrations, hot paths.

## Deep mode

Run `platform/check deep <paths...>` over the files the Project changed, for duplication and dead code, and say in the report if the repository has no deep check. Read the Review ledger's recommendations, drops and owner corrections. The review is read-only: it changes no file and opens no pull request. A Project review has no plan document: check against the Project design instead, and that anything lasting moved into code or a long-lived document.

Give a verdict on the Project design, as step 9 says, and report what you would change as **recommendations**. Each is something a Task could make, with its evidence and fix; the owner approves them and a Project plan Step makes them Tasks. Report what you saw that needs no change as observations. Where the Project's checks against the design or the long-lived documents turn up a gap, that is a recommendation too.

Propose a **pitfall entry** for anything that recurred across Tasks or escaped a light review, as a recommendation of kind `pitfall`, in the words it would take in the lens Skill's "Known pitfalls". Where a tool could catch it instead, propose the check rule, the ruff rule or the import-linter contract, and say so. Also propose removing a "Known pitfalls" entry that raised nothing true across the Project. A Task adds or removes the entry; the review does not.

## Design mode

For a Task or Project design, with no diff. Read the document and the repository; run no check and read no diff. The nine steps above do not apply; do this instead, one pass per lens:

- **Intent**: each Outcome is delivered by a part of the Design, and no part of the Design is unasked for by an Outcome.
- **Architecture**: the Design against the architecture documents (`architecture`, read against the document, not a diff).
- **Security**: where the Design takes outside input (`security`).
- **Tests**: each Outcome is checkable by someone who did not build it (`test-first`).
- **Steer**: each real choice is a judgement call, and each name the Design relies on is verified, meaning opened in the repository with `rg` or a read, as `design-writing` says.
- **Planner**: read the document as the engineer who must plan it and cannot ask its author. Use only the document and the repository. Report the questions you would still need answered, where a wrong guess would matter, each with why the answer changes the plan, ranked by importance. Skip what the document leaves to the builder, what you could decide yourself, and wording. Answer none of them. If nothing important is left, say "nothing important left".

For a Task design, check the file map and Execution plan only if written; an unwritten plan with a stated blocking question is not a finding. Refute each candidate against the repository, as step 6 says, and drop one you cannot show from the document or the code. Each finding names the section, the sentence, the evidence and the fix. Report the findings, then `not_checked` for any lens skipped. Give no `pass` or `fail`.

## The owner's direction is part of the spec

The owner's `feedback` and comments are part of the spec, together with the plan.

- A change the owner asked for that the plan omits is correct. Check that it was made, does what was said, has a test where one is expected, and that the pull request records it under "Departures from the design". A missing or unrecorded request is a finding. Never report it as unplanned or unrelated.
- Never ask for an owner-requested change to be removed, reverted or weakened.
- Where the owner's direction and the plan conflict, the owner wins. State it plainly in the summary ("The plan said X; the owner asked for Y, and the change does Y"). It is not a finding.
- Where you think the request itself is wrong, say so and still pass: raise a **`steer` flag** with what you found, why it matters and what you suggest. The owner answers it, and the answer reaches the Task's next Step.

## Findings carry their evidence

A finding names its lens, its file and line, the problem in one sentence, **the evidence in the code that shows it**, and the fix. A finding without evidence is not reported. Fewer, surer findings win: a reviewer that raises much raises noise, and noise costs a whole round.

Findings go to the author, who answers them as `receiving-review` says.
