---
name: validate
description: How to validate a Task's pull request as an independent, read-only reviewer and report a verdict with findings. Load when asked to validate a Task or its pull request.
---

The validate step reviews a Task's pull request against the Task's design and execution plan. The procedure is `giving-review`: load it and follow it. This Skill adds only what is specific to the step.

This is a Step Skill: it gives the order of work for one kind of Step and is loaded first. The discipline Skills it names are loaded at the points it names, and hold the how.

- **Inputs** come from the context: the Task's design section, the pull request diff (`gh pr diff` with the number given), and the owner's `feedback` and `comments`, if any.
- **A Project's closing Task** (type `project_review`) has no design section; review it by the closing-Task checks `giving-review` names.
- **Read-only.** Never commit, push or comment, and change no file.
- **Report** as the outcome contract in your context says: the verdict, and the findings (each a concrete must-fix item; none for a pass). The summary states any owner-versus-plan conflict.
