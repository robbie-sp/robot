---
name: design-writing
description: How to work out and write a design - what is required and why, and a sketch of the result and how it differs from today. Load when a Task, feature or change needs a design before it is planned.
---

A design says what is required, why, and what the state will be after implementation, and how that differs from the current state (for example UI, data model, key interfaces, architecture). It gives the reader enough to know what to expect from the code afterwards and to steer. It leaves implementation details (setup, step ordering, coding details, testing, validation) to the plan (see `plan-writing`, which holds the Task template). This method fills the template's Design and feeds its Steer: uncertainties, judgement calls and open questions found here go to the Steer.

**Ground first.** Before proposing anything, find the nearest existing component doing the same kind of work and read it. Classify it as direct precedent, adjacent, a counterexample, or none found, and say what is reused and what is not. Open every file, function or interface the design names; any other name is an uncertainty in the Steer. Existing code shapes how the work is built, not what it must do.

**1. Requirements.** Brainstorm before proposing. From the Task description and the context it names, write down:
- the goal, who it is for, and why it is wanted;
- what must be true when it is done (each checkable);
- anti-goals: what would make this a failure although it works;
- constraints from the specification, architecture and standards;
- open questions. Where an owner is not present, decide, state the assumption and its reason, and flag it; stop under `judgement` only if the answer cannot be guessed safely.

**2. Options.** For each real choice, drop the weak alternatives, then sketch each survivor concretely with its trade-off and pick one, with the reason. Where one way fits, say so and why the others do not. Prefer the simplest that meets the requirements.

**Asking for a spike.** End `needs_input` with `spikes` only when (1) the answer decides between recorded options or changes an interface or the plan's order, (2) reading the repository, installed source and documentation cannot answer it, and (3) it is about behaviour, not what the owner wants. One question per spike, at most two per design; more means flagging the Task as too uncertain to design. When you rerun with the results, record each under the choice it informs, in the Options and the Steer, as evidence.

**3. The result.** Sketch the state after implementation, and say what differs from now (and what stays the same). Cover whichever apply:
- **UI and user flows**: what the user or calling Session does, step by step, and what they see.
- **Key interfaces**: a new interface or component boundary is designed twice, under opposing constraints; record what each gives up, and the rejected one as a judgement call. Check each interface: can it have fewer methods or parameters, can more complexity move behind it, is it a pass-through that only forwards, does testing it need everything around it mocked (too coupled)? Every option it exposes traces to an Outcome or an owner decision. The boundaries other parts depend on (commands, endpoints, files, function signatures, data shapes). Where an interface changes, show it as a code snippet: the signature or shape before and after, not the body.
- **Architecture**: which parts exist, change or go, and how they connect.
- **A new flow**: walk it once with a concrete input, naming the component that owns each hop and what happens when it fails. A hop that cannot be named from the code is an uncertainty.
- **New stored data**: who writes it, who reads it and when, and how it changes or ends. A field nothing reads is removed.
- **A new seam between components**: the producer, the consumer, the contract, who owns its failure, and whether a reference is pinned or floating.
- **Rollout**, where stored data, a running service or a shared interface changes: the order of steps, why each is safe to ship alone, and how to undo it.
- **Failure and edge behaviour**: what happens on bad input and on errors, stated concretely.

**4. Out of scope.** List what is deliberately not done; each deferral names the seam kept now and what would reopen it.

**Form.** Visual first (see `visual-design`): a flow or state diagram for flows, a structure diagram for architecture, a mockup for anything the owner sees. Prose carries the reasoning.

**Content rules**
- No placeholders ("TBD", "handle errors").
- Terms are those of the specification, used consistently.
- No implementation detail beyond what a reader needs to steer; the rest belongs in the plan.

**Proportion.** A design is as long as the contracts it states; cut repeated prose before a contract.

**Before finishing**, read the design against the Task description once: every requirement is met by something in the result, and nothing is proposed that was not asked for. It contradicts none of the evidence it cites, and a Task design departs from its Project design only with a reason stated as a judgement call.

**Reviewer's planner questions.** When a review returns them, sort each: the document or repository answers it, so edit the design; minor, so decide it and mark it as an own call in the Steer; or only the owner can answer it (preference, priority, cost), so make it a Steer open question, with a `steer` flag if it blocks the plan. Do not settle the owner's question yourself, even where the design says to decide when the owner is absent. One round: the answers are not sent back for a second pass.
