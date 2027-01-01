---
name: plan-writing
description: The Task template with the rules for each section, and how to write the Execution plan from an agreed design - ordered small steps, each with how it is tested. Load when writing any part of a Task's plan document.
---

A Task's plan document has one template. Each Step writes its part: `task-design` writes Goal, Outcomes, Steer and Design and no Execution plan; `task-design-plan` writes all five. The Execution plan does not reopen design decisions: if a step reveals one, fix the design first.

```markdown
## Task <n>: <title>

### Goal
### Outcomes
### Steer
### Design
### Execution plan
```

**Goal.** At most two sentences. What and why, never how.

**Outcomes.** Three to seven bullets, each a behaviour someone can check without reading the code: what a user, the owner or a calling Session sees, or what the system does. "The owner sees each document version in the client" is an Outcome; "add a `version` column" is not. Where they apply, include a security, a performance and an observability outcome, or say there is no new one.

**Steer.** What the reader can act on, and nothing else; the owner reads it first at a gate.
- **Uncertain:** what is not known, what rests on it, and what happens if it is wrong.
- **Judgement call:** the choice, the alternatives rejected and why, marked owner or technical. One with an obvious answer is left out.
- **Open question:** what the reader is asked to decide, marked "blocks the plan" where it does.

"None" is a valid Steer. When an open question blocks the plan, write no Execution plan: say in that section that it is unwritten and why, and raise the question as a `steer` flag (see `judgement`) so the owner can answer before the gate.

**Design.** Highly visual (see `visual-design`): it opens with a Today-versus-After diagram or table, then a part for each thing that changes: architecture as a structure diagram, a user flow as a flow or sequence diagram, UI as a mockup, a code interface as its signature before and after, stored data, failure behaviour. Prose under each part is a few lines of reasoning. `design-writing` says how the content is worked out.

**Execution plan.**
- **A file map** first: each file created or changed, its action and its responsibility. A new abstraction names the requirement that needs it or the existing pattern it follows; one with neither is removed. It has a row for each long-lived document the change makes stale and each roadmap entry it delivers, found by `rg`; where there are none it says so.
- **Steps** in order. Each is small enough to finish and check alone, and says what it changes (files, functions, interfaces), what it *consumes* from earlier steps, what it *produces* and which later step uses it, its failing test first (see `test-first`), and which uncertainty from the Steer it *retires*. It depends only on earlier steps. Risky or unknown parts come early, and the thing works end to end as early as possible. A step is done when the implementer can write exactly one reasonable thing. A test step names the test and its assertions with the design's literal values; a code step gives the signature, file and values the design pins; a verification step gives the command and the output that means pass. It carries no more code than that, even if asked for complete code: the implementer writes the code. A step folds in the setup, configuration and docs it needs: none is a step of its own, so a docs change is written inside the last code step of the feature it describes, never as a final step that edits only docs. Split steps only where a reviewer could reject one and approve the next.
- **Each assumption** says what the step does if it is wrong: take the alternative, or stop and flag.
- **Verification** names, for each Outcome, how it is shown (see `verification`).
- **Review Focus**: up to five inputs or failure modes the design implies but no Outcome or test covers, the ones most likely to hurt a user first. Add a test for each to the step that owns it. Write "none" if there are none; that means you checked. It does not repeat a Verification row.

A plan with structure, sequence or states carries a diagram.

**Before finishing**: every Outcome has a step and a verification; no step builds what no Outcome asks for; no "TBD", "TODO", "later", "handle errors", "add validation" or "similar to step N"; every name, signature and path is spelled the same in every step. Review Focus is present. The plan is not far longer than its design (over three times its length) and not mostly code blocks; a transcript is cut, and no code block is longer than a signature and its pinned values. Fix gaps in place.
