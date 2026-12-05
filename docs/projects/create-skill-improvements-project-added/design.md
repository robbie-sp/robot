# Skill improvements: design

## Task 1: Task template: plan-writing, design-writing, task-design skills

### Goal
Give a Task's design section one fixed template (Goal, Outcomes, Steer, Design, Execution plan) held by `plan-writing`, and a worked-out method for the Design held by `design-writing`, so the owner knows where to check and steer and the designer grounds the design in existing code first. `task-design`, `task-design-plan` and `project-design` refer to the template and end with a design self-review.

### Outcomes
- A Task section written by `task-design-plan` has Goal, Outcomes, Steer, Design and Execution plan, in that order, as `plan-writing` describes them.
- `task-design` writes the first four and stops; it writes no Execution plan.
- When an open question in the Steer blocks the plan, the Execution plan is left unwritten and the question is raised as a `steer` flag.
- `design-writing` makes a Session open the nearest existing component before designing, and walk a new flow, stored data and a new seam, as its method says.
- `task-design`, `task-design-plan` and `project-design` run a Design-mode self-review of `giving-review` as their last step before reporting.
- `execute` writes "As built" only where the build departs from the Execution plan.
- Each change landed has a baseline that failed; one whose baseline passed is dropped and the pull request says so.
- No new security, performance or observability outcome: only Skill text changes. `platform/check` passes, including `test_skill_layout.py`.

### Steer
- **Judgement call (technical): the template lives in `plan-writing`.** `task-design` loads it for the first four sections although it writes no plan. Rejected: `design-writing` holding the template, so `plan-writing` holds only the Execution plan's rules. That splits one template over two Skills, and a reader looking for "what does a Task section contain" would need both. `plan-writing` says which Step writes which section, so `task-design` reads only the first four.
- **Judgement call (owner): the Project design does not use the template.** It has its own altitude and parts (non-goals, anti-goals, constraints, approaches considered; `project-design` step 2), and Outcomes and an Execution plan do not fit it. It gains only the self-review. Rejected: Goal, Outcomes, Steer and Design at Project altitude, which would add a second set of rules to keep consistent for little gain. Reversible later by one edit to `project-design`.
- **Judgement call (owner): the section keeps the name "Steer".** A blocking open question in it is also raised as a `steer` flag, so the owner can answer before the gate. Rejected: renaming the section, which loses the name the roadmap and the owner already use. The cost is that one question can appear in two places; the flag carries the question and the section points to it.
- **Uncertain: the self-review depends on Task 2.** The Design mode of `giving-review` is added by Task 2 (ready, not yet built). Until it lands, the new last step names a mode that does not exist. If Task 2 is dropped or renamed the mode, this step points nowhere. This Task words the step as "review the design as `giving-review`'s Design mode says" so only that one phrase needs changing, and Task 2 must keep the name "Design mode".
- **Uncertain: scenarios may not run unattended.** `skill-testing.md` says a nested `pi -p --no-skills --skill <worktree path>` is unproven from inside a Session. If it does not authenticate, or the child sees other Skills, the execute step records that and which scenarios the owner must run attended. It does not skip the baseline silently.
- **Open question: none blocks the plan.**

### Design
Today a Task section has two subsections with no fixed parts; after, five, each filled by a named Step.

```mermaid
flowchart LR
  subgraph Today
    A1["### Design<br/>design-writing"] --> A2["### Plan<br/>plan-writing"]
  end
  subgraph After
    B1["### Goal"] --> B2["### Outcomes"] --> B3["### Steer"] --> B4["### Design"] --> B5["### Execution plan"]
  end
```

Who writes which part, and where the review sits:

```mermaid
flowchart LR
  TD["task-design<br/>Goal, Outcomes, Steer, Design"] --> SR1["Design-mode self-review"]
  TDP["task-design-plan<br/>all five; Execution plan only<br/>if no blocking question"] --> SR2["Design-mode self-review"]
  PD["project-design<br/>Project design, no template"] --> SR3["Design-mode self-review"]
  SR1 & SR2 & SR3 --> R["report"]
  EX["execute<br/>As built under Execution plan,<br/>only on departure"]
```

**`plan-writing`** is rewritten to hold the template, as the roadmap's draft wording gives it: the section skeleton, then a rule per section. Its frontmatter description changes from "write an implementation plan" to also cover the Task template. The rules, each a short paragraph:

| Section | Rule |
|---|---|
| Goal | At most two sentences; what and why, never how. |
| Outcomes | Three to seven checkable behaviours; security, performance, observability outcome or "none new". |
| Steer | Uncertainties, judgement calls (owner or technical), open questions (mark those that block the plan); "None" is valid; a blocking question is also a `steer` flag. |
| Design | Opens with a Today-versus-After diagram or table, then only the parts that change; `design-writing` says how it is worked out. |
| Execution plan | File map; ordered steps each with consumes, produces, failing test, uncertainty retired; assumptions with a fallback; verification per Outcome. |

The existing plan rules (small steps, no full code, no placeholders, consistent names) stay and move under Execution plan. The closing check becomes the roadmap's: every Outcome has a step and a verification, no step builds what no Outcome asks for, no placeholder phrases, names spelled alike.

**`design-writing`** keeps its four numbered parts and gains the method, as additions inside them rather than a second structure:
- *Ground first*, before Options: nearest existing component, classified as direct precedent, adjacent, counterexample or none, and what is reused; every file, function or interface the design names has been opened, any other name goes to the Steer as an uncertainty.
- *The result* gains: a new interface designed twice (smallest, and fitting the most frequent caller) with the rejected one recorded as a judgement call; an interface check (fewer parameters, complexity behind it, pass-through, needs everything mocked); a new flow walked once with a concrete input; new stored data (writer, reader, end of life; unread field removed); a new seam (producer, consumer, contract, failure owner, pinned or floating).
- *Rollout* where stored data, a running service or a shared interface changes.
- Out of scope names the seam kept and what would reopen it; proportion; a closing check against the evidence cited.
- It refers to `plan-writing` for the template and says its output fills Design and feeds the Steer.

**Step Skills** (interface before and after, as text):
- `task-design`: "write `### Design`" becomes "write Goal, Outcomes, Steer and Design, as `plan-writing` gives them"; "write no `### Plan`" becomes "write no Execution plan"; a final step: self-review.
- `task-design-plan`: the two-subsection list becomes the five sections; the Execution plan is written only when the Steer has no blocking question, otherwise the section says it is unwritten and why, and a `steer` flag is raised; final step before commit: self-review, fix what it finds.
- `project-design`: a step before commit: self-review.
- `execute` step 4: "(design and plan)" becomes "the section"; "As built" goes under the Execution plan and only where the build departs from it.
- `giving-review` step 1 names `### Design`, then `### Plan`; it changes to "the Task's design section (Goal to Execution plan)" so it is not left naming headings that no longer exist. Task 2 owns the rest of that Skill.

**Failure behaviour.** The Skills are text, so the failures are in use. A Session that finds the Design mode missing runs the self-review as `giving-review` self-review mode on the section and notes it; it does not skip the step. Nothing parses the headings: `grep` finds no code reading `### Plan` or `### Design`, only prompts and tests whose fixtures are independent of these Skills.

### Execution plan
**File map**

| File | Action | Responsibility |
|---|---|---|
| `apps/development/skills/plan-writing/SKILL.md` | change | holds the Task template and per-section rules |
| `apps/development/skills/design-writing/SKILL.md` | change | the method that fills Design and feeds the Steer |
| `apps/development/skills/task-design/SKILL.md` | change | writes the first four sections; self-review |
| `apps/development/skills/task-design-plan/SKILL.md` | change | writes all five; blocking-question rule; self-review |
| `apps/development/skills/project-design/SKILL.md` | change | self-review step only |
| `apps/development/skills/execute/SKILL.md` | change | "As built" under Execution plan, only on departure |
| `apps/development/skills/giving-review/SKILL.md` | change | step 1 heading names only |

No new files and no new abstraction. The sample section the scenarios use is a fixture in the pull request description, not a file. Names `test_skill_layout.py` checks stay: Skill names, `plan-writing`, `design-writing`, the three mode names and nine step titles of `giving-review`.

**Steps** (a Skill edit is tested by the method of `skill-testing.md`; the "test first" is the baseline)

1. **Prove the harness.** Run `pi -p --no-skills --skill <worktree>/apps/development/skills/plan-writing` on a trivial prompt. Produces: a yes or no on authentication, only the named Skill visible, and a cost per run. Retires: the scenario-harness uncertainty. If no: record it, write the edits from the roadmap's wording, and list every scenario as "owner to run" in the pull request; do not claim a test.
2. **Baseline the template.** Consumes step 1. Scenario: `task-design-plan` and today's Skills on a small invented Task (add a flag to a CLI command), five runs. Quote each failure: a section without Outcomes, implementation-shaped outcomes, a Steer of invented uncertainty, a missing "no new security outcome". Template existence makes a structural failure certain, so the baseline that decides wording is the per-section rules: Outcomes written as implementation, a blocking question not raised.
3. **Edit `plan-writing`.** The smallest wording that addresses the step 2 failures, starting from the roadmap draft. Rerun the scenario, five runs against the control; close any new loophole. Produces: the template step 4 to 6 refer to.
4. **Baseline and edit `design-writing`.** One scenario per addition: grounding (a Task beside an existing component that the design must reuse), two interfaces, flow walk, stored data, seam, rollout. For each, five control runs on the current Skill. A scenario the control passes: that addition is dropped, and the pull request names it. Failures get the smallest wording, rerun with the change.
5. **Edit the Step Skills** `task-design`, `task-design-plan`, `project-design`, `giving-review` (step 1 only). Scenarios: a Task design Step writes four sections and no Execution plan; a Task with a planted blocking question yields no Execution plan and a `steer` flag; a design with a planted flaw (an Outcome nothing delivers) is caught by the self-review, and where the Design mode is missing the fallback runs. Baseline first, then with the change.
6. **`execute` baseline.** A build that follows the plan exactly, five runs: does it write "As built"? If the control passes, change only the heading name and the words "(design and plan)"; if it fails, add the smallest guidance.
7. **Check.** `platform/check` passes; read each edited Skill once against the roadmap's change for it and against the Outcomes.

**Assumptions.** If the Design mode is absent when step 5 runs, word the self-review step as above and flag it (`judgement`). If a baseline run costs too much, run three per variant, say so, and flag.

**Verification** (`verification`)

| Outcome | Shown by |
|---|---|
| Five sections in order | the step 3 scenario output, plus reading `plan-writing` |
| `task-design` writes four and stops | step 5 scenario output |
| Blocking question gives no plan and a `steer` flag | step 5 scenario output |
| `design-writing` method used | step 4 scenario outputs against their controls |
| Self-review is the last step | reading the three Skills; step 5 planted-flaw scenario |
| `execute` writes "As built" only on departure | step 6 result |
| Each change has a failing baseline or is dropped | the pull request table: scenario, baseline, with-change, runs |
| `platform/check` passes | `platform/check` run alone, result read |

**Before finishing** each Outcome above has a step and a verification, and no step edits a Skill the Outcomes do not name.
