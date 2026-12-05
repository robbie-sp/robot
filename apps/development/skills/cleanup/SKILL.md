---
name: cleanup
description: How to do a Project's last Task - move what must last from its working documents to its one lasting home, and deliver a pull request. Load when asked to clean up a finished Project.
---

This is the execute step of the Project's closing Task (type `project_review`). It applies the refactor that Task's review step asked for, adds the pitfall entries the review proposed, and moves what must last from the Project's working documents to its lasting home.

This is a Step Skill: it gives the order of work for one kind of Step and is loaded first. The discipline Skills it names are loaded at the points it names, and hold the how.

1. **Collect the input items** (owner `feedback`, pull request `comments`, validation `findings`, a merge error). Load `receiving-review` and handle them as it says, as the execute step does. Skip none.
2. **Apply the review's pitfalls.** Add each pitfall entry it proposed to the "Known pitfalls" section of the lens Skill it belongs to, remove each entry it proposed removing, and add the check rule where it proposed a rule instead.
3. **Read** the working documents the context lists, under `.working-documents/` (the Project design and each Task's accepted plan), and the merged Tasks' code.
4. **Move each lasting fact to its one home**; the working documents stay in Development, and you delete nothing of them: rationale and constraints into docstrings and tests; changes to concepts or architecture into the long-lived documents. Apply `document-standards`: each fact lives in exactly one place, nothing is copied.
5. **Remove leftovers.** Look for branches and worktrees left over from the Project (Task branches, local and remote, and their worktrees) and remove them, except the branch of this pull request and your own worktree.
6. **Run the check** and read the result, as `verification` says.
7. **Deliver.** Load `pull-request`: commit, push, open the pull request or update it.
8. **Report** as the outcome contract in your context says: the pull request number.

Never merge or close the pull request.
