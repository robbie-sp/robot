---
name: plan-writing
description: How to write a Task's plan and design - the decisions with reasons, then ordered small steps each with how it is tested. Load when writing or revising a plan or design for a Task or other multi-step change.
---

A Task's design and plan are one piece of work, written together: the design records the decisions and why, the plan orders the steps that carry them out. There is no separate design Skill.

**Design** (`### Design`): each decision as a choice with its reason and the alternative rejected; what is out of scope. Decide before planning, so steps do not hide choices.

**Plan** (`### Plan`): steps in order. Each step:

- is small enough to finish and check on its own;
- says what it changes, naming the files and interfaces involved, and how it is tested (the failing test comes first, see `test-first`);
- does not carry the full code. Code belongs in the implementation; the plan says what is built and why.

The plan ends with how the whole is verified (see `verification`).

**Where it goes.** Both are written into the Task's design document. It is visual first: a plan that has structure, flow or states carries a diagram (see `visual-design`).

**Content rules**
- No placeholders: nothing like "handle errors", "add validation" or "TBD". Say which errors, which validation.
- Names are consistent from step to step: a function, file or term is called the same thing everywhere.
- Each step depends only on earlier steps.

**Before finishing**, read the plan against the Task description once: every requirement has a step that delivers it, and no step adds what was not asked. Fix gaps in place.
