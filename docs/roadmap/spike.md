# Spike

## Outcome

When a Task's design turns on something reading cannot settle, such as how a library, pi or the running platform behaves, the planning Step asks for a spike instead of guessing. The Manager runs a spike Step, which answers the question with evidence and keeps nothing it changed. The planning Step then reruns with the findings and records them under the design choice they inform, where the owner sees them at the gate.

```mermaid
sequenceDiagram
    participant P as plan Step
    participant M as Manager
    participant S as spike Step
    P->>M: needs_input, spikes: [question]
    M->>S: start spike Step (question, asked_by)
    S->>M: answered?, conclusion, evidence (no PR)
    M->>P: rerun with spike results
```

## Scope

**In:**
- **A `spike` Step kind**, declared last in the `build` Task type: `steps: [plan, execute, validate, spike]`. Core only starts kinds the list declares. Nothing ever advances into `spike`, because validate only returns `Rerun` or `Settled`. Core is unchanged, and a comment in the manifest says `spike` runs only on request.
- **Its outcome**: answered or not, the conclusion, and the evidence. There is no `pr_number`, so `execute` is not reused.
- **The Manager.** A planning Step's `needs_input` with `spikes` starts spike Steps one at a time, with no Note, and does not block the Task. When the last one finishes, the Manager reruns the asking Step with the results. It rejects a spike outcome that names a pull request.
- **The spike prompt**, and a context section that shows the rerun planning Step its results.
- **Two tests**: a planning Step that asks for a spike starts one; a finished spike reruns the Step that asked. The probe code a spike writes is deleted and never tested.
- **A new Step Skill, `spike`**: frame the question as a decision; plan where to look; investigate by reading first, probing only when reading cannot answer; stop when answered, or when the next step needs a kept change, a credential or the owner; report the conclusion and evidence; delete every probe, push nothing, and open no pull request. A failing test is not a spike, so it goes to `debugging`.
- **`design-writing`, the rule for asking.** Ask for a spike only when the answer decides between recorded options or changes an interface or the plan's order; reading the repository, installed source and documentation cannot answer it; and it is about behaviour, not about what the owner wants. One question per spike, and at most two per design. Needing more means flagging the Task as too uncertain to design.

**Out:**
- Project-level spikes. They need the Project design Step, Development app Task 5.
- A Core notion of on-demand Steps. Worth building only when a second such Step appears.

## Depends on

Nothing. The Task design Step (Development app Task 4) can use the spike Step once it lands, because a spike reruns whichever kind asked.

## Proposed Tasks

1. **Spike Step and Skill.** Everything in scope, in one pull request.

## Done when

- A planning Step on a Task that turns on how a library behaves asks for a spike. The spike Step answers it without opening a pull request, and the planning Step's rerun records the evidence under the design choice.
- `platform/check` passes, including the two tests.
- Development specification §3 and architecture §2 and §4 describe the spike Step and its Skill.

## Risks and open questions

- **The limits are only wording.** Nothing in code stops a third spike. Accepted for now.
- **Push rights.** A spike Session can push; the Skill forbids it, and the Manager rejects an outcome that names a pull request.
- **The manifest list no longer reads purely as an order.** The comment covers it.
