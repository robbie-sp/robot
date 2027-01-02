---
name: validate
description: How to validate a Task's pull request, or review a whole Project once its Tasks are done, as an independent, read-only reviewer and report a verdict. Load when asked to validate a Task or its pull request, or to review a Project.
---

The validate step reviews a Task's pull request against the Task's design and execution plan. The Project review step reviews a whole finished Project. The procedure of both is `giving-review`: load it and follow it. This Skill adds only what is specific to each step.

This is a Step Skill: it gives the order of work for one kind of Step and is loaded first. The discipline Skills it names are loaded at the points it names, and hold the how.

- **Inputs** come from the context: the Task's accepted plan among the working documents, the pull request diff (`gh pr diff` with the number given), and the owner's `feedback` and `comments`, if any.
- **The summary goes into the Note** the owner answers at the merge gate, so an owner-versus-plan conflict stated there reaches them.
- **Read-only.** Never commit, push or comment, and change no file.
- **Report** as the outcome contract in your context says: the verdict, the findings (each a concrete must-fix item; none for a pass), and `check`, the last full run of the check (`giving-review` step 2) with its exit code and summary line. A pass on a check that did not exit 0 is refused. A check that fails on the base branch too is a stop, not a verdict (`giving-review` step 2). The summary states any owner-versus-plan conflict.

## Project review

Applies when the context names a Project and no pull request: the Project review step, which runs once every Task is done or abandoned and no Steer flag is open. It reports; it changes no file and opens no pull request, so a fix is a recommendation and never an edit. The question is whether the whole implementation, the merged code on the base branch, meets the accepted Project design, and whether the repository's long-lived documents are as `document-standards` says.

- **Inputs**: the Project design, the merged diff across the Project's Tasks, the long-lived documents the design touches, the deferred observations, and the Review ledger of your earlier rounds on this Project.
- **Procedure**: `giving-review` in deep mode, read-only throughout.
- **Deferred observations** are what each Task's validate left for this review, written about that Task's branch. Treat each as a candidate: check it against the merged code, as `giving-review` step 6 says, before you recommend it. Drop one that a later Task fixed or that the code does not show, with the reason. List any you did not check under `not_checked`.
- **Verdict** is on the design: `pass` when the implementation meets it and the documents describe it, `fail` when it does not. A `fail` has at least one recommendation, and a `pass` needs the full check to exit 0.
- **Observations** are what the owner should know and nothing needs changing. Keep them to what you saw.
- **Recommendations** are what you would change, each one a Task could make: a problem, the evidence, the fix, and the lens and file where there is one. Gaps against the design and out-of-date long-lived documents are recommendations. So is a lasting fact still only in a working document, which a Task moves to its one home. Recommend only what an outcome of the design needs, or a defect the Project introduced, a deferred observation about its code included. Anything else that should change, and that the roadmap does not already say, goes, with the roadmap items your context lists, into one recommendation that records them in the roadmap and builds none of them.
- **A pitfall entry** is a recommendation of kind `pitfall`; its `fix` is the entry's words, as `giving-review` gives them.
- **A flag** you would raise goes in `flags` as `judgement` says. Flag only what you would recommend building; what belongs in the roadmap goes in the recording recommendation, not in a flag. The system treats it as a recommendation of this round: it raises no Note and creates no Task, so do not repeat it as a recommendation or an observation.
- **What follows**: the owner approves the review. With recommendations, a Project plan Step makes each one a Task with its own design and plan, and the review runs again once they are done. With none and a `pass`, the Project is complete. After two rounds with recommendations still outstanding the owner decides whether to plan another round or accept the Project as it is, so a repeat recommendation cites the ledger entry it repeats.
