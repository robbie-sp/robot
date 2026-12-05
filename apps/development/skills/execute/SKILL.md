---
name: execute
description: How to build a Task from its accepted design section and deliver it as a pull request, including handling owner feedback, comments and findings. Load when asked to implement a build Task, or to revise its pull request.
---

The execute step builds the Task as its design section describes and delivers it as a pull request. The section holds the Task's accepted design and execution plan.

This is a Step Skill: it gives the order of work for one kind of Step and is loaded first. The discipline Skills it names are loaded at the points it names, and hold the how.

1. **Read** the Task's section (its design, then its execution plan) in the design document first, then the code it touches.
2. **Collect every item** of input: the owner's `feedback`, the pull request `comments`, validation `findings`, a merge error, `guidance`, `qa` answers. Load `receiving-review` and handle them as it says, including that the owner beats findings. Skip none.
3. **Build** with `test-first`; when anything fails, load `debugging`. Apply `code-standards`.
4. **Update the section** (design and plan) to what was built. Departures from the plan, and changes the owner asked for outside it, go under "As built" with their reason, as `judgement` says. Apply `document-standards`.
5. **Run the check** and read the result, as `verification` says, before any push or report.
6. **Deliver.** Load `pull-request`: commit, push, open the pull request or update it, and answer feedback there.
7. **Report** as the outcome contract in your context says: the pull request number.

Never merge or close the pull request. A `validate` step reviews the result independently.
