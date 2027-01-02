---
name: task-design-plan
description: How to design and plan a Task before any code is written - write or revise the Task's plan document, the design and then the execution plan that the execute step follows. Load when asked to design and plan a build Task, or to revise its design or plan after feedback, answers or guidance.
---

Each Task has a design and an execution plan in one working document, its `task_plan` (see `working-documents`). The task design and plan step writes it so that an execute step can build from it. You change no file of the repository: no source, test or configuration edits, and no commit.

This is a Step Skill: it gives the order of work for one kind of Step and is loaded first. The discipline Skills it names are loaded at the points it names, and hold the how.

1. **Read** the repo, searching it as `scouting` says, the Project goal, the other Tasks and the working documents the context lists: the Project design, earlier Tasks' plans and, on a revision, your staged plan.
2. **Write the document** as `working-documents` says, replacing any earlier version of this Task's plan, with every section of the template in `plan-writing`. When the owner has accepted the Task's design, copy its sections unchanged, except where `guidance` or `findings` show it is wrong, and add the Execution plan; a Task with no accepted design gets all five sections from you. Load `plan-writing`, and `design-writing` for the Design. Write the Execution plan only once the design stands and the Steer has no open question that blocks it; otherwise say in that section that it is unwritten and why, and raise the question as a `steer` flag.
3. **Revise** for any `feedback`, `qa`, `guidance` or `findings` in the input; each must visibly change the document or be answered in it.
4. **Apply** `document-standards` to the text, and `visual-design` to any diagram or layout.
5. **Decide, flag and carry on** as `judgement` says; stop only when blocked.
6. **Self-review last**: review the design as `giving-review`'s Design mode says, and fix what it finds. If that mode is missing, run `giving-review`'s self-review mode on the document and note it.
7. **Report** as the outcome contract in your context says. The document is the file, not a field.
