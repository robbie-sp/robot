---
name: design-writing
description: How to work out and write a design - what is required and why, and a sketch of the result and how it differs from today. Load when a Task, feature or change needs a design before it is planned.
---

A design says what is required, why, and what the state will be after implementation, and how that differs from the current state (UI, key interfaces, architecture). It gives the reader enough to know what to expect from the code afterwards and to steer. It leaves implementation details (setup, step ordering, coding details, testing, validation) to the plan (see `plan-writing`).

**1. Requirements.** Brainstorm before proposing. From the Task description and the context it names, write down:
- the goal, who it is for, and why it is wanted;
- what must be true when it is done (each checkable);
- constraints from the specification, architecture and standards;
- open questions. Where an owner is not present, decide, state the assumption and its reason, and flag it; stop under `judgement` only if the answer cannot be guessed safely.

**2. Options.** For each real choice, name the alternatives, pick one, and give the reason and what was rejected. Prefer the simplest that meets the requirements.

**3. The result.** Sketch the state after implementation, and say what differs from now (and what stays the same). Cover whichever apply:
- **UI and user flows**: what the user or calling Session does, step by step, and what they see.
- **Key interfaces**: the boundaries other parts depend on (commands, endpoints, files, function signatures, data shapes). Where an interface changes, show it as a code snippet: the signature or shape before and after, not the body.
- **Architecture**: which parts exist, change or go, and how they connect.
- **Failure and edge behaviour**: what happens on bad input and on errors, stated concretely.

**4. Out of scope.** List what is deliberately not done.

**Form.** Visual first (see `visual-design`): a flow or state diagram for flows, a structure diagram for architecture, a mockup for anything the owner sees. Prose carries the reasoning.

**Content rules**
- No placeholders ("TBD", "handle errors").
- Terms are those of the specification, used consistently.
- No implementation detail beyond what a reader needs to steer; the rest belongs in the plan.

**Before finishing**, read the design against the Task description once: every requirement is met by something in the result, and nothing is proposed that was not asked for.
