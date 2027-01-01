---
name: task-design
description: How to write or revise only the design of a Task, stopping before the execution plan so the design can be accepted first. Load when asked to design a Task without planning it, or to revise a Task design after feedback, answers or guidance.
---

A Task design says how the Task is built and why. This Step writes the template in `plan-writing` and stops before its Execution plan. You write the Task's `task_plan` document (see `working-documents`) and change no file of the repository.

This is a Step Skill: it gives the order of work for one kind of Step and is loaded first. The discipline Skills it names are loaded at the points it names, and hold the how.

It shares its mechanics with `task-design-plan`: reading (searches go to scouts, as `scouting` says), the document, and the report. Follow that Skill for them, with one difference: write no Execution plan, and do not edit an existing one except where a revised design requires it, and then say so.

1. **Write or replace the sections before the Execution plan**, as `plan-writing` gives them and `working-documents` says where. Load `design-writing` for the Design: how it is built and why, detailed enough to plan from, with any departure from existing code or tests stated and justified.
2. **Revise** for any `feedback`, `qa` or `guidance`; each must visibly change the design or be answered in it.
3. **Apply** `document-standards`, and `visual-design` for any diagram.
4. **Self-review last**: review the design as `giving-review`'s Design mode says, and fix what it finds, before reporting. If that mode is missing, run `giving-review`'s self-review mode on the sections and note it.
