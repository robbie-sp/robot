---
name: design-writing
description: How to work out and write a design - requirements first, then the proposed behaviour, user flows and high-level interfaces. Load when a Task, feature or change needs a design before it is planned.
---

A design says what is built and why, before anyone says how. It ends where the plan begins: it holds no implementation steps (see `plan-writing`).

**1. Requirements.** Brainstorm before proposing. From the Task description and the context it names, write down:
- the goal and who it is for;
- what must be true when it is done (each checkable);
- constraints from the specification, architecture and standards;
- open questions. Where an owner is not present, decide, state the assumption and its reason, and flag it; stop under `judgement` only if the answer cannot be guessed safely.

**2. Options.** For each real choice, name the alternatives, pick one, and give the reason and what was rejected. Prefer the simplest that meets the requirements.

**3. The proposal.** Describe, in this order, whichever apply:
- **User flows**: what the user or calling Session does, step by step, and what they see.
- **Behaviour changes**: what is different from today, including what stays the same.
- **High-level interfaces**: the boundaries other parts depend on (commands, endpoints, files, function signatures, data shapes), named and typed but not implemented.
- **Failure and edge behaviour**: what happens on bad input and on errors, stated concretely.

**4. Out of scope.** List what is deliberately not done.

**Form.** Visual first (see `visual-design`): a flow or state diagram for flows, a structure diagram for interfaces, a mockup for anything the owner sees. Prose carries the reasoning.

**Content rules**
- No placeholders ("TBD", "handle errors").
- Terms are those of the specification, used consistently.
- No implementation detail beyond what an interface needs; that belongs in the plan.

**Before finishing**, read the design against the Task description once: every requirement is met by something in the proposal, and nothing is proposed that was not asked for.
