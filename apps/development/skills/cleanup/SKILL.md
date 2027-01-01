---
name: cleanup
description: How to do a Task that moves what must last from a finished Project's working documents to its one lasting home, and adds the pitfall entries a Project review proposed. Load when a Task asks to clean up a Project.
---

A Project review recommends this work where a lasting fact is still only in a working document, or where it proposed a pitfall entry. A Project plan Step makes it an ordinary Task, which an execute Step builds; this Skill is the discipline for what such a Task does.

1. **Read** the working documents the context lists (the Project design and each Task's accepted plan), the Task's description, and the merged Tasks' code.
2. **Move each lasting fact to its one home**; the working documents stay in Development, and you delete nothing of them: rationale and constraints into docstrings, tests or the README beside the code; changes to concepts or architecture into the long-lived documents; what was built comes out of the roadmap. Apply `document-standards`: each fact lives in exactly one place, nothing is copied.
3. **Add the pitfall entries** the Task's description gives to the "Known pitfalls" section of the lens Skill each belongs to, remove each entry it asks to remove, and add the check rule where it names a rule instead.
4. **Remove leftovers.** Look for branches and worktrees left over from the Project (Task branches, local and remote, and their worktrees) and remove them, except the branch of this pull request and your own worktree.
