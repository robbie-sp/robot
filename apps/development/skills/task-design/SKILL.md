---
name: task-design
description: How to write or revise only the design of a Task, stopping before the execution plan so the design can be accepted first. Load when asked to design a Task without planning it, or to revise a Task design after feedback, answers or guidance.
---

A Task design says how the Task is built and why. This Step writes `### Design` and stops before the plan. The only file you change is the design document; no source, test or configuration edits.

This is a Step Skill: it gives the order of work for one kind of Step and is loaded first. The discipline Skills it names are loaded at the points it names, and hold the how.

It shares its mechanics with `task-design-plan`: reading, the heading, leaving other sections alone, commit and report. Follow that Skill for them, with one difference: write no `### Plan`, and do not edit an existing one except where a revised design requires it, and then say so.

1. **Write or replace `### Design`** under the heading the context gives. Load `design-writing`: how it is built and why, detailed enough to plan from, with any departure from existing code or tests stated and justified.
2. **Revise** for any `feedback`, `qa` or `guidance`; each must visibly change the design or be answered in it.
3. **Apply** `document-standards`, and `visual-design` for any diagram.
