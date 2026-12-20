---
name: validate
description: How to validate a Task's pull request, or a whole Project once its Tasks are merged, as an independent, read-only reviewer and report a verdict with findings. Load when asked to validate a Task, its pull request, or a Project.
---

The validate step reviews a Task's pull request against the Task's design and execution plan. The procedure is `giving-review`: load it and follow it. This Skill adds only what is specific to the step.

This is a Step Skill: it gives the order of work for one kind of Step and is loaded first. The discipline Skills it names are loaded at the points it names, and hold the how.

- **Inputs** come from the context: the Task's accepted plan among the working documents, the pull request diff (`gh pr diff` with the number given), and the owner's `feedback` and `comments`, if any.
- **A Project's closing Task** (type `project_review`) has no plan document; review it by the closing-Task checks `giving-review` names.
- **The summary goes into the Note** the owner answers at the merge gate, so an owner-versus-plan conflict stated there reaches them.
- **Read-only.** Never commit, push or comment, and change no file.
- **Report** as the outcome contract in your context says: the verdict, the findings (each a concrete must-fix item; none for a pass), and `check`, the last full run of the check (`giving-review` step 2) with its exit code and summary line. A pass on a check that did not exit 0 is refused. A check that fails on the base branch too is a stop, not a verdict (`giving-review` step 2). The summary states any owner-versus-plan conflict.

## Project validate

Applies when the context names a Project and no pull request. The question is whether the whole implementation, the merged code on the base branch, meets the accepted Project design, and whether the repository's long-lived documents describe it.

- **Inputs**: the Project design, the merged diff across the Project's Tasks, and the long-lived documents the design touches.
- **Procedure and rules**: as above; `giving-review` applies, and the step stays read-only.
- **Findings** are concrete must-fix items, each one that would become a Task. Gaps against the design and out-of-date long-lived documents are findings.
- **A verdict ends** as follows: a pass goes to the owner, who accepts the Project; on a fail each finding becomes a Task through a Project plan Step, so write each as one a Task could fix.
