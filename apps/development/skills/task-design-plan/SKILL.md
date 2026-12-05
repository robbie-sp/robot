---
name: task-design-plan
description: How to design and plan a Task before any code is written - write or revise its section of the Project's design document, the design first and then the execution plan that the execute step follows, and push it. Load when asked to design and plan a build Task, or to revise its design or plan after feedback, answers or guidance.
---

Each Task has a design and an execution plan in one section of the Project's design document. The task design and plan step writes that section so that an execute step can build from it. The only file you change is the design document; no source, test or configuration edits.

This is a Step Skill: it gives the order of work for one kind of Step and is loaded first. The discipline Skills it names are loaded at the points it names, and hold the how.

1. **Read** the repo, the Project goal, the other Tasks and the design document (create it if missing).
2. **Write or replace this Task's section** under the heading the context gives, with two subsections, design first and then plan:
   - `### Design`: what is built and why. Load `design-writing`.
   - `### Plan`: the execution plan, ordered small steps that the execute step follows to build the design. Write it only once the design stands. Load `plan-writing`.
3. **Revise** for any `feedback`, `qa` or `guidance` in the input; each must visibly change the section or be answered in it.
4. **Leave other Tasks' sections untouched.**
5. **Apply** `document-standards` to the text, and `visual-design` to any diagram or layout.
6. **Decide, flag and carry on** as `judgement` says; stop only when blocked.
7. **Commit and push** the design document, as `pull-request` says for commits.
8. **Report** as the outcome contract in your context says: the commit you pushed and the full text of the section.
