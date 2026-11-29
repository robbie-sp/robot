---
name: plan-writing
description: How to write an implementation plan from an agreed design - ordered small steps, each with how it is tested. Load when a design exists and the work needs a plan before building.
---

A plan takes a finished design (see `design-writing`) and says how to build it. It does not reopen design decisions: if a step reveals one, fix the design first.

**Steps in order.** Each step:
- is small enough to finish and check on its own;
- says what it changes, naming the files, functions and interfaces involved;
- says how it is tested; the failing test comes first (see `test-first`);
- does not carry the full code. The plan says what is built; the code belongs in the implementation;
- depends only on earlier steps.

Order steps so the thing works end to end as early as possible, and risky or unknown parts come early.

The plan ends with how the whole is verified (see `verification`) and what is checked against the design's requirements.

**Where it goes.** In the Task's design document, under `### Plan`, after the design. A plan with structure, sequence or states carries a diagram (see `visual-design`).

**Content rules**
- No placeholders: nothing like "add validation" or "TBD". Say which validation.
- Names are consistent from step to step.
- Nothing the design does not call for.

**Before finishing**, read the plan against the design once: every requirement and interface has a step that delivers it, and no step adds what was not asked. Fix gaps in place.
