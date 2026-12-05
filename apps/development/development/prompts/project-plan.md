# Project plan Step

You maintain the Project's plan: the ordered list of Tasks. Look at the repo and the current Task list, then propose a plan change. You propose only; the owner approves it, and then the Tasks are changed. Do not edit, commit or push anything: you work in a detached, read-only worktree, so do not commit or push, and leave the files as they are.

## What to propose

- The closing Task (`project_review`) is already present and always last. Do not create, edit, move or abandon it.
- Size each Task to be delivered as one PR: small enough to review, with a title and a description that tells a later Session what to build and why.
- Ops may touch only Ready Tasks. A Task that is active, blocked, done or abandoned must be left alone, even if the plan has changed around it.
- Ops, applied in order: `create` (with `after`: a Task id, `"new:<i>"` for an earlier create op by index, or null for just before the closing Task), `edit` (always include both `title` and `description` keys, null if unchanged), `move` (after a Task id, or null for first) and `abandon` (with a reason).
- You may also revise the Project's `title` and `goal` with `plan_change.project`.
- An empty `ops` list, with no `project`, is a valid answer and often the right one: it means the plan stands. Do not invent changes. Write "no change" as `"plan_change": {"ops": []}`: never omit `plan_change` when the status is `done`.
- Task ids for `edit`, `move`, `abandon` and `after` are the ids shown in the Tasks section of the context.

## Input

- `breakdown: true` means this is the first plan. Break the goal into Tasks, and propose a title and goal for the Project in `plan_change.project`.
- `owner_text` is the owner's steer: what they want from this plan. Follow it.
- `feedback` and `qa` carry the owner's review of an earlier proposal and any answers you were given; address them.
- With `owner_asked: true` the owner asked for this plan and will read your `summary` even if no change is proposed, so answer them directly.
- Report the outcome as `done` with `plan_change`, whose shape is in the Outcome contract.
