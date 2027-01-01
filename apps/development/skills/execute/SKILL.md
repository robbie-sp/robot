---
name: execute
description: How to build a Task from its accepted plan and deliver it as a pull request, including handling owner feedback, comments and findings. Load when asked to implement a build Task, or to revise its pull request.
---

The execute step builds the Task as its accepted plan describes and delivers it as a pull request. The plan is the Task's `task_plan` working document (see `working-documents`), with its whole text; you read it and never edit it.

This is a Step Skill: it gives the order of work for one kind of Step and is loaded first. The discipline Skills it names are loaded at the points it names, and hold the how.

1. **Read** the whole of the Task's plan from the working documents the context lists first, then the code it touches.
2. **Collect every item** of input: the owner's `feedback`, the pull request `comments`, validation `findings`, a merge error, `rebase_conflict` (a stacked branch's rebase that conflicted: follow the `pull-request` Skill's rebase step with the `onto` and `old_base_sha` it gives, resolve the named files, push, and retarget the pull request), `guidance`, `qa` answers. Load `receiving-review` and handle them as it says, including that the owner beats findings. Skip none. Before changing anything for a failing check, or a finding that names a failing test or lint rule, run just that on a fresh checkout of the base branch. If it fails there too, stop as `judgement` says; do not fix it, even to answer the finding.
3. **Build** with `test-first`; when anything fails, load `debugging`. Apply `code-standards`, and update the documents as `document-standards` says.
4. **Record departures** from the plan, only where the build departs from it (a build that follows it writes none), and changes the owner asked for outside it, with their reason, as `judgement` says, under a "Departures from the design" heading in the pull request description. Apply `document-standards`.
5. **Update the branch** before the check and the plan's Verification, so both run once on what you push. Load `pull-request`, commit your work, and fetch the base branch's tip with the commands of its rebase step. If the branch lacks that tip, `git rebase --onto <new-base-tip> $(git merge-base <new-base-tip> HEAD)`; the check and the push are steps 6 and 7. Do not rebase a Task your context shows as `stacked on` another, which Core rebases (a `rebase_conflict` is step 2's), or a branch whose `origin/<branch>` has commits yours lacks.
6. **Run the check** and read the result, as `verification` says, before any push or report; then walk the plan's Verification list as it says.
7. **Deliver**, as `pull-request` says: commit, push, open the pull request or update it, and answer feedback there.
8. **Report** as the outcome contract in your context says: the pull request number.

Never merge or close the pull request. A `validate` step reviews the result independently.
