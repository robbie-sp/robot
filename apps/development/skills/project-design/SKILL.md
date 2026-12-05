---
name: project-design
description: How to design a new Project, or revise or complete a Project design after feedback, answers or guidance - visual first, only real choices recorded, at the altitude of the specification. Load when asked to design a Project or to revise its design.
---

The Project design says what the Project is for and how it will be shaped, so that Tasks can be planned from it. The only file you change is the design document the context names; no source, test or configuration edits.

This is a Step Skill: it gives the order of work for one kind of Step and is loaded first. The discipline Skills it names are loaded at the points it names, and hold the how.

1. **Read** the request or the captured design, the repository, `context/` and any existing Project design. A captured design is checked against the repository and the standards and completed, not redone.
2. **Write the Project design** where the context says, at the altitude of specification §3: what the Project is for and must do (behaviour, goals, non-goals, anti-goals, constraints), then architecture, main interfaces and key design changes, with the approaches considered. No Task breakdown and no implementation detail; that is the Project plan's job. Load `design-writing`.
3. **Record only real choices**: the options, the one chosen, and why. A choice with one obvious answer is not recorded. Where the idea is visual, a diagram or mockup comes first: load `visual-design`.
4. **Ask only what the repository cannot answer and the owner must decide.** Attended, ask. Unattended, decide, record and flag as `judgement` says; stop only when blocked, with the question.
5. **Revise** for any `feedback`, `qa` or `guidance` in the input; each must visibly change the design or be answered in it.
6. **Apply** `document-standards` to the text.
7. **Commit and push** the design document, as `pull-request` says for commits.
8. **Report** as the outcome contract in your context says, if there is one; otherwise say what the design now says and what is open.
