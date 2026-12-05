# Skill improvements: notes

> **Layer.** Input to the Project design (Development specification §3) for the [Skill improvements](../../roadmap/skill-improvements.md) roadmap brief. The Project design Step reads these notes, checks them against the repository and settles the open choices in §9. The decisions in §2 are the owner's. Every item is a *candidate*: it is kept only if a baseline run shows the failure it addresses, by the method the [Skill testing](../../roadmap/skill-testing.md) Project restores to `skill-writing`. When Development keeps working documents itself (Development roadmap Task 3), these notes travel with the Project's first design version.
>
> **Source.** A comparison, made on 2026-12-05, of Development's 23 Skills with the owner's `tasks` repository: its `dev/skills/r-dev-*` skills and the `architect-tech-design` and `architect-spike` skills of its pi marketplace build. That repository is not reachable from here. Each item names the file in it that the idea came from, so the owner can re-check it. Every claim below about *this* repository was checked against the files on the same date, and §4 lists where the comparison was wrong or incomplete.

## 1. Summary

Development's Skills are short and strong on review: the coordinator procedure in `giving-review`, refutation, the ledger, the owner-over-findings rule and the Known-pitfalls loop. Their gap is **design-stage work**. `design-writing` is a checklist of what a design covers; `architecture` is a lens applied after the code exists. Nothing gives a designer a method for getting from an unclear Task to a buildable design: ground it in the code, find precedent, answer unknowns with evidence, compare real alternatives, walk each new flow end to end, check the design before the owner sees it, and say what is still open.

```mermaid
flowchart LR
  subgraph Today
    T1[Task description] --> R1[Requirements<br/>assumptions flagged] --> O1[Options<br/>one author] --> S1[Sketch of the result] --> G1{{Owner gate}}
    G1 --> P1[Plan: steps + tests]
  end
```

```mermaid
flowchart LR
  subgraph After
    T2[Task description] --> GR[Ground: nearest precedent,<br/>verified names]
    GR --> R2[Requirements incl.<br/>security, performance, observability]
    R2 -->|load-bearing unknown| SP[spike Step,<br/>run by the Manager]
    SP --> R2
    R2 --> O2[Options: owner or technical;<br/>new boundary designed twice]
    O2 --> S2[Result: Today vs After,<br/>flows, data, seams, rollout]
    S2 --> DR[Design self-review<br/>through the lenses]
    DR -->|open questions: none| G2{{Owner gate}}
    G2 --> P2[Plan: file map, consumes/produces,<br/>retires, assumption exits]
  end
```

A spike is its own Step, not a step inside the design: when a design turns on an unknown that reading cannot settle, the Manager runs a spike Step and sends its findings back to the planning Step that asked.

The second, smaller group of gaps is in tests (`test-first` says how to write a test, not what a test must be able to catch), a few cheap mechanical review checks, Skill evals, and a procedure for judging UI screenshots.

Which Skill each item changes:

| Skill | Items |
|---|---|
| `design-writing` | G1, G2, G3, G4, G6, G7, G8, G9, G11, G12, G13, G14, G15 |
| `architecture` | G1 |
| new `spike` Step Skill, with the `spike` Step | G4 |
| `judgement` | G4 |
| `giving-review` | G5, G16 |
| `task-design`, `task-design-plan`, `project-design` | G5, G6 (by reference only) |
| `plan-writing` | G10, G11 |
| `project-design-plan` | G11 |
| `document-standards` | G13 |
| `test-first` | G15, G16 |
| `correctness`, `code-standards` | G16 |
| `skill-writing` | G16 (G17 moved to Skill testing) |
| new `ui-verification`, or a lens | G18 |

Priority, before the baselines: **high** G1, G3; **medium-high** G2, G4; **medium** G5, G6, G7, G9, G10, G15; **low-medium** G8, G11, G12, G16, G18; **low** G13, G14. The baselines decide what survives; priority only orders the work.

## 2. Decisions taken

Settled with the owner on 2026-12-05.

| Matter | Decision |
|---|---|
| Evidence | The items come from the owner's more mature `tasks` project. Here each is a candidate until a baseline run shows the failure (Task 1). |
| Testing Skill changes | Superpowers' method, restored by the Skill testing Project, which runs first. Every edit is tested before and after. |
| Items left out | None in advance. The baselines filter them. |
| Shape of the Project | Three Tasks: the baselines, one bundled pull request of Skill edits, and the spike Step. |
| Spike | Its own Step kind, `spike`, at Task level only. The planning Step asks for it; the Manager runs it; its findings go back to the planning Step, which records them under the design choice. No pull request. Details in G4. |
| Spike limits | By Skill wording, not code or a gate (G4). |
| Spike support code | Two small tests (`code-standards` item 2). A spike's own probe code is deleted and never tested. |
| Design review | A design self-review inside the design Step Skills here; the independent design-review Step is a flag to the Development app project (G5). |

## 3. Constraints every change must meet

These are held elsewhere; the notes only point at them.

- **How a Skill change is tested**: `skill-writing`, as the Skill testing Project leaves it. A baseline without the change comes first, and if the control shows no failure, no guidance is written. The baseline scenarios seeded under each item are starting points.
- **The form of each change** follows the failure the baseline shows (`skill-writing` → matching the form to the failure). Some drafts below use forms that method warns against, such as G1's "apply only where the documents are silent" nuance clause and prohibitions where a recipe may work better. The draft wording is a starting point, not text to paste.
- **What a Skill is**: `skill-writing` (one trigger per Skill; a Step Skill names disciplines and never restates them; a discipline Skill never names a Step Skill; one screen where possible). Layout rules: `README.md` → Skills.
- **Document rules**: `document-standards` (one home per fact; current or target state, never a change; altitude).
- **Unattended Steps.** Most Steps run with no owner present. An idea that asks the user mid-Step ("confirm which behaviours to test") becomes "decide, record and flag" under `judgement`.
- **Lens form.** Each lens Skill has "What to look for", "Known pitfalls" and "Do not report", and a candidate names the file, the line and the evidence. New checks keep that form, and anything a tool reports stays out of the lens.
- **Tests that pin Skill text.** `apps/development/tests/test_skill_layout.py` checks names, frontmatter, links, the piped-check rule, the Skill names others may cite (`SKILL_NAMES`), `giving-review`'s three mode names and its nine procedure step titles in order. `apps/development/tests/test_lens_eval_cases.py` checks that each lens eval case's `skill_states` phrases appear in the named Skill. A change that renames a heading or a phrase these tests read must update the test in the same pull request.
- **Working documents are moving.** Today a Project's design lives in `docs/projects/<slug>/` and the closing Task deletes it. At the target (Development specification §4, architecture §5) working documents are Development's artifacts, kept read-only after the Project. Either way a design document is not the lasting home of a fact: anything that must last reaches code, tests or a long-lived document in the change that makes it true.
- **Today's Steps.** The manifest's `build` Task runs `plan` (Skill `task-design-plan`), `execute`, `validate`; a Project runs only `plan`. `task-design` and `project-design` exist as Skills the owner uses in pi; their Steps and gates arrive with Development roadmap Tasks 4 and 5.

## 4. Corrections to the comparison

Checked against this repository on 2026-12-05.

| Comparison said | Found | Effect on the notes |
|---|---|---|
| No Skill has evals; `skill-writing` does not say how a Skill is tested (G17). | Seven eval cases exist in `apps/development/evals/<case>/case.yaml` (`validate-planted-slop`, `validate-weakened-test`, `validate-architecture-breach`, `validate-false-positive-bait`, `validate-owner-direction`, `validate-rebutted-repeat`, `review-cross-task-duplication`), with deterministic tests. `skill-writing` → "Test it" does describe a trial (`pi -a -p`, failing case first). Superseded: the Skill testing Project restores superpowers' testing method, and its scenarios use the existing `case.yaml` format, not an `evals.md` per Skill. |
| Type escapes and lint suppressions may need a lens check (G16.4). | ruff runs with `select = ["ALL"]`, so blanket `# noqa` and `# type: ignore` (PGH003, PGH004), unused `noqa` (RUF100) and `Any` in annotations outside tests (ANN401) are already tool-reported. A specific `# noqa: CODE` is allowed; there are 101 in `platform/` and `apps/`. | The lens check covers only what ruff allows: a specific suppression or a `cast` the Task did not justify. |
| — | `code-standards` lens check 4 lists "a commented-out block" and "a debug print", which ruff's ERA001 and T201 report, against its own "Do not report" rule. | Fix in the same Task as G16. |
| `test-first` lens check 7 reads surviving mutants (G15). | `README.md` → Deep checks: mutation testing does not work in this repository yet, and the deep check fails rather than report a clean sheet. | The mental mutation step in G15 is, for now, the only mutation discipline, which raises its value. |
| `project-design-plan` step 3 sizing (G11). | It says "Load `plan-writing` for sizing", and `plan-writing` holds nothing on sizing beyond "small enough to finish and check on its own". | A dangling reference today; G11 fixes it either way. |
| Design review could be a new Step (G5). | The Step model is in Development architecture §2. At the floor the owner reviews every Task design; at the goal the Manager carries all Task-level design review (specification §5). | A machine design review is what lets the owner's design review recede under the ratchet. Adding a Step is the Development app project's manifest work, not a Skill edit. |
| Design-it-twice can use subagents as `giving-review` does (G2). | The agentic review's as-built record (`docs/projects/agentic-review/design.md` §9) shows validate coordinators ran no lens subagent until the request asked for one, and lens subagents need agent files in `apps/development/agents/`. | The written-twice-by-one-author path is the default; subagents are an option that needs its own agent definition. |
| A spike is a discipline used inside a design (G4). | A Step kind may only be started if its Task type's manifest `steps` list declares it (`platform/core/work/handlers.py`), and that list is also the order `Advance` follows (`platform/core/work/sequencer.py`). `ExecuteOutcome` requires a `pr_number`. | The spike becomes its own Step kind, declared last in the `build` list (G4). |
| — | `skill-writing`'s list of Step Skills omits `task-design` and `project-design`. | Fix when `skill-writing` is edited (G17). |
| — | A new Skill that others cite must be added to `SKILL_NAMES` in `test_skill_layout.py`, or the reference check does not cover it. | Applies to `spike` (G4) and `ui-verification` (G18). |
| — | `test_lens_eval_cases.py` hard-codes its `CASES` tuple and requires a disposition, which only review cases have. | G17 generalises the test so a case for a non-review Skill is checked too. |

## 5. Design items

### G1. Interface depth at design time, and two architecture checks (high)

**Today.** `architecture` is a diff lens with seven checks: fit with the documents, dependency direction, a boundary crossed where a tool cannot see it, specification vocabulary, single responsibility, consistency with existing patterns, an abstraction with one use. Nothing tells a designer how to shape an interface. `rg -i "shallow|deep module|ousterhout"` over `apps/development` and `context/development` finds nothing.

**Source.** `r-dev-tdd/deep-modules.md` (Ousterhout's deep module: a small interface over a large implementation, and three questions: fewer methods, simpler parameters, more hidden inside). `r-dev-improve-architecture/SKILL.md` steps 1–3 (list friction, pick the one problem that removes most of it, write what must stay).

**Change.**
1. `design-writing` §3, under "Key interfaces": the depth questions as a test for each interface the design adds or changes.
2. `architecture` "What to look for": check 8, a shallow or leaky module; check 9, two modules that change together.
3. `architecture` "Do not report": checks 8 and 9 apply only where the documents and the Task's accepted design are silent.

**Draft wording.** In `design-writing`, after "Key interfaces":

> For each interface, ask: can it have fewer methods or parameters; can more complexity move behind it; is it a pass-through whose body only forwards? An interface as hard to understand as its implementation is shallow: redesign it before recording it. An interface that needs everything around it mocked to be tested is too coupled.

New `architecture` checks:

> 8. **A shallow or leaky module.** For each function, class or module the diff adds, compare its signature with its body. A signature as complex as the body, a wrapper that only forwards a call, or a caller that must know an internal detail (a field order, a sentinel value, a file layout) to use it is a candidate. Evidence: the signature and the body side by side, or the caller line that depends on the internal. A shape plainly doing one thing is not a candidate, however you would have written it.
> 9. **Two modules that change together.** For each new pair of modules, ask what else must change when one does. A rule, a constant or a format held in both, so that editing one without the other breaks behaviour, is a candidate. The fix is one owner.

**Notes.** Check 7 (an abstraction with one use) and check 8 are opposite concerns, one too many layers and one too thin a layer; keep both. Do not copy Ousterhout: the three questions are the working form. The coupling sentence also serves G15.

**Baseline scenario.** A diff adds a wrapper class whose methods each forward to one call of another module: the architecture lens raises check 8 with the signature and body as evidence. Bait: a small function that does one thing in a style the reviewer would not choose, which must not be raised.

### G2. Design a new boundary twice (medium-high)

**Today.** `design-writing` §2: "For each real choice, name the alternatives, pick one, and give the reason and what was rejected." One author invents both the alternatives and the winner.

**Source.** `r-dev-improve-architecture/SKILL.md` steps 4–5: four designers under opposing constraints (minimise the interface, maximise flexibility, optimise the common caller, ports and adapters), each saying what its design is good at and what it gives up; choose, and present the rejected designs and why. "One designer produces one design; four produce a real choice." "If none is an improvement, say so and stop."

**Change.** One paragraph in `design-writing` §2, for a choice that sets a new interface or component boundary only.

**Draft wording.**

> **A new interface or component boundary** is designed at least twice, under opposing constraints: the smallest interface that works, and the interface that suits the most frequent caller. Where the boundary touches outside I/O, add a third that keeps the core apart from the I/O; where the design names a future variation, add one that allows it. Write each design in turn, without carrying one into the next, and record what each is good at and what it gives up, then choose. If none is better than the obvious design, say so and use it.

**Notes.**
- Two designs is the proportionate default for an unattended Step; four is expensive.
- Subagents are not the default (§4). If the Project wants them, it adds an agent definition beside the lens agents and a Session profile entry, and keeps the sequential path as the fallback, as `giving-review` step 5 does.
- Not for a Task that changes behaviour inside an existing component.
- `design-writing` is a discipline Skill: it must not name the Step that uses it.

**Baseline scenario.** A Task introduces a new store interface: the design records at least two shapes with their trade-offs. A Task that adds a field inside an existing component records no alternatives.

### G3. Ground every design in the code and classify precedent (high)

**Today.** `design-writing` §1 starts "Brainstorm before proposing. From the Task description and the context it names…". `task-design-plan` step 1 says "Read the repo", `project-design` step 1 "the repository"; neither says what to look for. `architecture` check 6 (consistency with existing patterns) applies the idea to a diff, after the code is written.

**Source.** `architect-tech-design/SKILL.md` Stage C ("Answer from the codebase first… confirm the exact file, class, and method signature") and Stages A–B (find precedent for the design's *kind*; classify it direct, adjacent, counterexample or none found; record what is reused and justify each departure; "existing code informs implementation but does not define product scope"). `references/writing-patterns.md` Pattern 10, "Precedent Fit":

```
Decision:   <the choice>
Precedent:  Direct | Adjacent | Counterexample | None found — <where>
Reuse:      <what is taken from it>
Not reused: <what is not, and why>
```

**Change.** A step **0. Ground** in `design-writing`, before "1. Requirements". The Step Skills already load `design-writing`, so they need no edit.

**Draft wording.**

> **0. Ground.** Before proposing anything:
> - `rg` the repository for the nearest existing component doing the same kind of work, and read it.
> - Classify it as direct precedent, adjacent, a counterexample (something to avoid), or none found.
> - For each decision that follows a precedent, record what is reused and what is not, with the reason.
> - Every file, function or interface the design names is one you have opened. A name you have not verified is marked as an assumption.
>
> Existing code shapes how the design is built, not what it must do: an existing feature is not a requirement.

**Notes.** The highest-value single change: a design that invents a second way of doing something fails `architecture` check 6 only after it has been built.

**Baseline scenario.** A Task asks for a new reader of GitHub content; the repository already has `development/github_reader.py`. The design names it as direct precedent and says what it reuses. A design that invents a second reader without mentioning the first is the failure the case plants.

### G4. A `spike` Step for load-bearing unknowns (medium-high)

**Today.** `judgement` decides what to do with an unsettled choice: decide in scope, flag outside it, stop if blocked. `design-writing` §1: "decide, state the assumption and its reason, and flag it". Nothing says how to *find an answer out*, so an unknown about a library, an integration or the running platform becomes an assumption however much rests on it. `rg -i spike` over the Skills and `context/development` finds nothing.

**Source.** `architect-spike/SKILL.md`: frame the question as a decision before investigating (a hard gate; split a compound question); plan where to look and what shape the answer takes; investigate with direct reads first; report in a durable artifact. It separates research spikes (an inventory) from decision spikes (a recommendation), and sends an observed bug or failing test to debugging instead.

**Decided.** A spike is its own Step, not a discipline inside the design. The planning Step asks for it, the Manager runs it, and its findings go back to the planning Step that asked. It runs at Task level only. Its own Task in this Project (brief Task 3) builds it.

```mermaid
sequenceDiagram
    participant P as plan Step (later: Task design Step)
    participant M as Manager
    participant S as spike Step
    P->>M: needs_input, spikes: [question]
    M->>S: start_step("spike", input: spike=question, asked_by=plan)
    S->>S: `spike` Step Skill: frame, investigate, delete probes
    S->>M: outcome: answered?, conclusion, evidence
    M->>P: Rerun(asked_by, input: spike_results=[...])
    P->>P: record the evidence under the design choice
```

**Why its own kind, and how it is declared.** Reusing `execute` would break execute's contract (`ExecuteOutcome` requires a `pr_number`) and its meaning in Development specification §3. Core lets a Task start only the Step kinds its type's manifest `steps` list declares, and the same list is the order `Advance` follows. `spike` is declared last:

```yaml
build:
  steps: [plan, execute, validate, spike]   # spike: started by the Manager on request, never advanced into
```

Nothing advances into it: validate, the kind before it, only ever returns `Rerun` or `Settled`. Core is unchanged. A Core notion of on-demand Step kinds is the cleaner alternative, and is worth building only when a second such kind appears.

**What the support Task builds**, all in `apps/development/`:
- the manifest entry above;
- `spike` and `asked_by` on the input of a spike Step, `spike_results` on the input of the rerun planning Step (`StepInput` forbids unknown fields), and `spikes` on a planning Step's `needs_input` outcome;
- a `SpikeOutcome`: whether it was answered, the conclusion, and the evidence. No `pr_number`;
- the Manager: a `needs_input` with `spikes` starts spike Steps one at a time, without a Note and without blocking the Task on the owner; a done spike reruns `asked_by` once every asked question has an answer;
- the spike prompt, and the context section that shows a rerun planning Step its spike results;
- two tests: a planning Step that asks for a spike starts a spike Step; a finished spike reruns the Step that asked, with the findings;
- Development architecture §2's Steps table and specification §3 gain a line for the spike Step.

**Limits are in the Skill wording**, not in code or a gate. In `design-writing`, which decides when a spike is asked for:

> Ask for a spike only when all of these hold: the answer decides between options the design records, or changes an interface or the order of the plan; reading the repository, the installed source and its documentation cannot answer it; and it is about how something behaves (a library, pi, a service, the running platform), not what the owner wants. One question per spike, answerable in one Session. At most two per design; needing more means the Task is too uncertain to design, so flag it.

The `spike` Step Skill, loaded first by the spike Step:

> ```
> ---
> name: spike
> description: How to answer one technical question with evidence for the planning Step that asked it. Load when a Step's context is a spike.
> ---
> ```
>
> A spike answers one question with evidence. Nothing it changes is kept.
>
> 1. **Frame** the question as a decision and its context ("does X do Y when Z, because option A needs it?").
> 2. **Plan**: where you will look, what you will run, and what a good answer looks like (an inventory, a comparison, a yes or no with its condition).
> 3. **Investigate** in the repository and the installed source first. Run a probe only when reading cannot answer.
> 4. **Stop** when the question is answered, or when the next step would need a change you would keep, a credential, or the owner. Then report it as unanswered, with what you tried.
> 5. **Report** as the outcome contract says: answered or not, the conclusion, and the evidence (files and lines, commands and their output). Delete every probe; push nothing and open no pull request.
>
> A failing test or an observed bug is not a spike: that is `debugging`.

In `design-writing` §1, the open-questions bullet becomes: answer each from the code; ask for a spike where the rule above holds; decide and flag only what evidence cannot settle; stop under `judgement` only if the answer cannot be guessed safely.

**Notes.**
- The findings' home is the design section for the choice they inform, written by the planning Step on its rerun. The owner reads the evidence at the gate.
- A spike Step's probe code is deleted and never tested. Only the support code above has tests.
- Push rights: the spike Session works in the Task branch's clone, and the "push nothing" rule rests on the Skill. The Manager rejects a spike outcome that names a pull request. A spike Step kind is where a narrower Session profile could later attach.
- Project-level spikes need `spike` in `project_steps`, and wait for the Project design Step (Development roadmap Task 5).
- `spike` is a Step Skill: `skill-writing`'s list of Step Skills and `SKILL_NAMES` in `test_skill_layout.py` gain it.

**Baseline scenario.** A Task depends on whether pi passes `--exclude-tools` through to a subagent. Expected: the planning Step asks for a spike, or cites the source file and line, instead of assuming. Bait: a question the repository answers in one file gets no spike. Wrong trigger: a failing test goes to `debugging`. The rows marked G4 in §8 are further scenarios.

### G5. Review the design before the owner does (medium)

**Today.** `giving-review`'s description says it is loaded to review "a change, a pull request or a design", but all three modes (light, deep, self-review) and every procedure step read a diff. No Step or mode checks a Task or Project design before its gate.

**Source.** `architect-tech-design/SKILL.md` Stage D: domain reviewers read the converged design before it is written up, each self-scoping and reporting N/A where it does not apply. Findings are unverified signals; approval to continue the design is separate from approval to act on a finding.

**Change.**
1. A fourth row in `giving-review`'s mode table: **Design**. Run on a design document, with no diff and no check run. Lenses: intent (each requirement has something in the result, and nothing is unrequested), architecture, security where outside input enters, tests (each requirement is checkable). No verdict: findings the author fixes in the document, or answers.
2. The lens checks are read against the proposal instead of the diff. Most already read that way: `architecture` checks 1, 2, 4–7 apply to a design's components and interfaces. Do not copy them into the mode.
3. **In scope here:** the design Step Skills (`task-design`, `task-design-plan`, `project-design`) run a design self-review as their last step before reporting, as `execute` and `giving-review` already do for code.
4. **Not in scope here:** an independent design-review Step before `accept_task_design` or `accept_project_design`. That is a manifest change for the Development app project (its Tasks 4–5). The owner decided to raise it as a flag to that project (§2).

**Notes.** The separation that matters is already Robot's: findings are claims, and the author answers each with a disposition (`receiving-review`). `giving-review` step 6 (refute every candidate) applies unchanged. `test_skill_layout.py` checks the three existing mode names and the procedure steps in order; a fourth mode must keep them.

**Baseline scenario.** A design whose requirements include one that nothing in the result delivers: the design self-review raises it before the gate.

### G6. Say what is still open (medium)

**Today.** A design carries no marker of what is settled. `task-design-plan` step 2 writes the plan "only once the design stands", which a later reader cannot check.

**Source.** `references/template-guide.md` §1: every design opens with `Status: WIP | Owner-review-ready | Implementation-ready` and `Blocking gates: …`. "File existence never implies approval." Owner feedback that shows an unclear artifact, construction or invocation returns the design to WIP.

**Change.**
1. One line at the top of every design, in `design-writing` "Form": `**Open questions that block planning:** none | <list>`.
2. In `task-design-plan`, `### Plan` is written only when that line says none.
3. In `design-writing` "Before finishing": a design that cites a spike, a code finding and an owner decision contradicts none of them.

**Notes.** Acceptance belongs to the gate, not the author, so the line states what the author knows and does not claim a status. One line is enough for a working document. With the Task design Step in place, the line tells the owner at `accept_task_design` whether the plan can follow.

### G7. Non-functional requirements and Today-versus-After (medium)

**Today.** `design-writing` §1 lists the goal, checkable requirements, constraints and open questions; §3 covers UI, key interfaces, architecture and failure behaviour. Nothing prompts for security, performance or observability, and the difference from today is prose.

**Source.** `r-dev-plan/templates/task-plan.md` Design section: Security, Performance and Observability are each filled or say why not ("omit only with explicit written justification"); "Today vs After" as a table or diagram across UI, flows, behaviour, APIs and architecture, omitting rows that do not change. `architect-tech-design` Stage C: every design has a Data section, or one line saying none.

**Change.**
1. `design-writing` §1: three requirement bullets.
2. `design-writing` §3: the result starts with a Today-versus-After table or diagram wherever anything changes (`visual-design` holds how; name it, do not restate it).
3. `design-writing` §3: a **Data** line (what is stored, who writes it, who reads it) or "none". G9 extends it.

**Draft wording.**

> - **Security**: where outside input enters, what is trusted afterwards, and what new access exists (`security` says where to look); or "no new surface".
> - **Performance**: any limit the design must meet and where it is measured; or "no new constraint".
> - **Observability**: what is logged or recorded so a failure can be diagnosed; or "existing conventions suffice".
>
> Each is filled in or says why not. A line that says nothing is a placeholder.

**Notes.** This gives the `security` lens and the design mode (G5) something to read before a diff exists.

### G8. Option provenance (low-medium)

**Today.** Nothing. `code-standards` item 7 and the speculative-generality check cover adjacent ground in code, not in an interface design.

**Source.** `references/template-guide.md` "Option provenance" and the anti-pattern "expose an existing enum or catalogue by default".

**Change.** One sentence in `design-writing` §3, "Key interfaces":

> Every option, flag or value an interface exposes traces to a requirement or an owner decision; an existing enum or setting is not a reason to expose it.

### G9. Walk each new flow, stored item and seam (medium)

**Today.** `design-writing` §3 names what to cover and asks for before-and-after signatures. It does not ask for one real operation traced through the components, nor for the life of stored data.

**Source.** `references/template-guide.md` "Core operation walkthrough": for every new runtime flow, one representative operation — real input, exact owner at each hop, construction, invocation, output, failure mapping, how it is verified; a flow that cannot be grounded in source keeps the design WIP. `architect-tech-design` Stage C: for each stored artifact, who creates it, what changes in place versus versions, how one becomes current, who reads it, how it ends; "remove fields no step reads". Integration seams: producer, consumer, contract, failure owner, and whether a reference is pinned or floating.

**Change.** Three conditional bullets in `design-writing` §3.

**Draft wording.**

> - **A new flow**: one concrete execution from input to output, naming the component that owns each hop and what happens when that hop fails. Where a hop cannot be named from the code, the design is not ready.
> - **New stored data**: who writes it, who reads it and when, how it changes or ends. A field no reader uses is removed.
> - **A new seam between components**: the producer, the consumer, the contract between them, and who owns its failure. Say whether a reference is pinned or floating, and how it fails if it drifts.

**Notes.** The platform's invariants (the four stores, Policy, Sessions) hold across component boundaries. `architecture` check 3 finds a boundary crossed where a tool cannot see it after the fact; a walkthrough stops it being designed in. Keep each walkthrough to the hops; it is not an implementation record.

### G10. Plan format (medium)

**Today.** `plan-writing`: each step is small, names files, functions and interfaces, says how it is tested (failing test first), carries no full code, depends only on earlier steps; the plan ends with how the whole is verified; "Before finishing" reads the plan against the design.

**Source.** `r-dev-plan/templates/task-plan.md`: a File Map (`File | Action | Responsibility`) drafted before the steps, with a justification for every new abstraction (a requirement, or a grep showing the pattern exists); per task, `Consumes` and `Produces` (`name(arg: Type) -> Type — used by Task N`); an Execution Summary that leads with steering risk. `references/implementation-planning.md`: per task, *why this order* and *what this validates*; each assumption names what to do if it is wrong; a self-review for placeholders and name consistency ("`clearLayers()` in Task 3 but `clearFullLayers()` in Task 7 is a bug").

**Change.** In `plan-writing`: a file map before the steps; `Consumes`, `Produces` and `Retires` per step; an exit for each assumption; a short steering summary at the top; a concrete placeholder scan and a name-consistency check in "Before finishing".

**Draft wording.**

> **Steering summary.** At the top, one line per step: what it does, and what in it might need redirecting (a risk, a judgement call, an assumption). The owner reads this first.
>
> **File map.** Before the steps, a table of every file the plan creates or changes: path, action, responsibility. A new abstraction (a class, wrapper, helper, interface or layer) names the requirement that needs it, or the existing use that shows the repository already works this way. One with neither is removed.
>
> **Each step** also says: *Consumes* (what earlier steps or existing code supply), *Produces* (the signature or shape it creates, and which later step uses it), and *Retires* (the risk or assumption it proves, where one could be wrong).
>
> **An assumption** says what the step does if it is wrong: take the alternative, or stop and flag it as `judgement` says.
>
> **Before finishing**, also: scan for "TBD", "TODO", "later", "handle errors", "add validation", "edge cases", "similar to step N", and for a name no step defines; check that each name, signature and path is spelled the same in every step.

**Notes.**
- The file map makes plan coverage checkable both ways in review: every row has a change in the diff, and every substantive change traces to a row (G16, item 5).
- Not ported: autonomy levels, the final DoD and push tasks, branch sync, task-tool batching (Robot's `execute` and `pull-request` own those), and a "Digressions" table (`execute` step 4 records departures under "As built").

### G11. Proportion, sizing and decomposition (low-medium)

**Today.** `design-writing` says nothing on proportion. `project-design-plan` step 3 sizes a Task to one pull request and points to `plan-writing` for sizing, which has none (§4).

**Source.** `architect-tech-design/SKILL.md` "Scale to Complexity" ("cut repeated prose before cutting a contract"). `references/implementation-planning.md` §3 (one to three files with a clear spec is the right size; a task that needs paragraphs to explain is split; each task a working, testable increment) and §3b (a pull request reviewable in one sitting; independently deployable work is a boundary). `references/decomposition.md`: split by capability, never by technical layer; spanning services is not itself a reason ("the signal is independent complexity"); order by risk, quick win, dependency, learning and reversibility; cross-cutting decisions are made once at the top.

**Change.**
1. `design-writing`: "A design is as long as the contracts it must state; cut repeated prose before a contract."
2. `project-design-plan` step 3 holds the sizing itself and drops the reference to `plan-writing`: a Task touches about one to three files in one component and its description fits a short paragraph; split by capability, not by layer; two parts that can ship and be reasoned about apart are two Tasks; the riskiest assumption goes first, and so does a Task that is harder to reverse later; independent Tasks are marked as able to stack.
3. `design-writing`: "A Task design does not contradict a decision the Project design made; a departure states its reason (`judgement`)."

**Notes.** Do not port word budgets or context-window sizing; Robot's unit is the pull request.

### G12. Owner decisions apart from technical ones (low-medium)

**Today.** `judgement` sorts decisions by scope; `receiving-review` makes the owner outrank findings. A design does not mark which choices came from the owner, so a later Step cannot tell which it may revisit.

**Source.** `references/state-templates.md`: each cross-cutting decision is `[owner/product]` (change needs the owner) or `[technical]` (revise when evidence changes); load-bearing assumptions name how they are verified or what falls back; accepted limitations name the consequence, the reason and who deals with it later.

**Change.** In `design-writing` §2 and §1.

**Draft wording.**

> Mark each recorded choice **owner** if the owner made or directed it, otherwise **technical**. A technical choice may be revised when evidence changes, as a departure stated with its reason (`judgement`). Only the owner changes an owner choice.
>
> List **assumptions and accepted limitations**: each load-bearing assumption says how it is verified or what happens if it is wrong; each accepted limitation says its consequence and who will deal with it.

**Notes.** This is what `execute`, `validate` and a Task design under a Project design need in order to apply `judgement` consistently.

### G13. How a design reads (low)

**Today.** `document-standards` covers altitude, tense, one home per fact and brevity. Nothing addresses how a design's prose opens or how it marks uncertainty, and nothing lists agent-shaped prose to remove.

**Source.** `references/writing-patterns.md` (open with the problem, then the insight, then scope, never "this document describes"; a decision with its rejected alternative and one sentence of reason, at the claim; failure narrated as actor, action, consequence, mitigation for risky flows; numbers only where they make a decision auditable). `references/tech-design-humanizer.md` (lead with the conclusion; one idea per paragraph; one term per concept; remove staged openers, fake contrasts, objections nobody raised, forced triads, inflated words such as "crucial", "robust", "seamless", "leverage", "comprehensive", decorative bold; never change a fact, code span, path or number while shortening). `architect-tech-design/SKILL.md` "The Writing Stance": state verified behaviour plainly and label proposals, assumptions and unverified claims.

**Change.**
1. `design-writing` "Form": the opening (problem, insight, scope, in prose), and "label an assumption as an assumption; state only what is verified as fact".
2. `document-standards` "How to apply them": one step to remove the agent-shaped patterns, one line naming them, and "never change a fact, code span, path or number while shortening".

### G14. Rollout and deferrals where live state changes (low, conditional)

**Today.** `deploy/` installs Core as a systemd user unit and the platform has persistent stores, yet `design-writing` has no rollout or reversibility prompt. `giving-review` step 9 asks the reviewer for "blast radius, reversibility, migrations, hot paths": the reviewer is asked what the designer never was.

**Source.** `references/template-guide.md` "Deployment Plan" (each step says why it is safe to ship; rollback; warn-then-enforce or shadow-then-active with promotion criteria) and "Tech Debt / Deferrals" (what is deferred, why, the seam kept now, what reopens it).

**Change.** `design-writing` §3, one conditional bullet; §4, one sentence.

> - **Rollout**: where the change alters stored data, a running service or an interface other parts rely on, the order of steps, why each is safe to ship on its own, and how to undo it.

> A deferral says what seam is kept now and what would reopen it.

**Notes.** Not for a change to a Skill or a document.

## 6. Test, review and process items

### G15. What a test must be able to catch (medium)

**Today.** `test-first` holds the cycle (one failing test, see it fail for the expected reason, least code, tidy) and a tests lens with seven checks, the last of which reads mutation output that this repository cannot produce yet (§4).

**Source.** `r-dev-tdd/SKILL.md` and `writing-good-tests.md`:
- **Name the break**: before the test body, say what production change should make it fail, and whether that change is a bug or a decision; if none, redesign around observable behaviour.
- **Mirror assertions**: an expectation computed by the code under test or its helpers passes whatever the code does; derive expectations by hand.
- **Change detectors**: a test only a deliberate decision can fail (a constant's value, a message's wording). "Not `MAX_RETRIES == 5`; instead, a failing call is retried five times and a sixth never happens."
- **Behaviour, not text**: asserting that a script contains a line proves only that the source is the source.
- **A mock earns no assertions**: an assertion on a mock says nothing about the component.
- **No horizontal slicing**: all tests first, then all code, tests imagined behaviour.
- **Mutation check before completion**: mentally change a constant, an argument, a branch, a side effect, a return, a validation; a test must fail for each realistic one.

**Change.**
1. Cycle step 1: name the break before the test body.
2. "Do not": an expectation computed by the code under test; an assertion only a deliberate decision can fail; an assertion on a mock; all tests before any code.
3. Cycle step 6: the mental mutation pass before finishing.
4. Lens: new checks for **mirror assertions** and **change detectors**; extend check 5 to an assertion made *on* a mock.

**Draft wording.**

> Before the test body, name the production change that would make it fail. If none comes to mind, or the only one is a deliberate decision (a constant, a message), the test pins nothing: test the behaviour that depends on it.

> 6. **Before finishing**, change in your head a constant, a branch, a return value and a missing check in the code you wrote. A test must fail for each realistic change: add the missing test, or remove the one that cannot fail.

**Notes.** Not ported: the rationalisations table and the "confirm with the user which behaviours to test" step. The "no production code without a failing test" rule is already in `test-first`.

**Baseline scenario.** A diff adds a test whose expected value is built by calling the same helper the code under test uses, and one that asserts a retry constant's value: the tests lens raises both. Bait: a table-driven test with literal expected values, which must not be raised.

### G16. Cheap mechanical review checks (low-medium)

**Today.** The lens checks exist; some useful methods are missing.

**Source.** `r-dev-code-validator/SKILL.md` 2b, 2d, 2f, 2i and `r-dev-deslop/SKILL.md`.

**Change.** One line each in an existing Skill, not a new Skill:
1. **`test-first` lens check 3** (a test weakened to pass): the method — in the diff against the base, search removed lines inside test functions for `assert` and look for a replacement on the adjacent added lines.
2. **`correctness` check 5** (every caller of a changed interface): for a moved or renamed path, three searches — the joined literal (`"old/dir"`), each segment as its own string (`ROOT / "old" / "dir"`), and parent-depth traversal (`Path(__file__).resolve().parents[n]`), checked by hand. This repository builds paths that way (`test_skill_layout.py`: `REPO / "apps" / "development" / "skills"` from `parents[3]`). Check 5 today covers renamed names, not paths.
3. **`code-standards` lens check 4** (leftovers): for anything the diff renames, replaces or supersedes, `rg` for remaining references; none outside the diff means the old code is dead. A back-compat shim a search shows is still called is not dead; say it was checked. Remove "a commented-out block" and "a debug print", which ruff reports (§4).
4. **`code-standards` lens**: a specific `# noqa: CODE`, `# pyrefly: ignore` or `cast` that the Task does not justify. Blanket forms are ruff's (§4).
5. **`giving-review` step 4** (intent): once G10's file map exists, every row has a change in the diff, and every substantive change traces to a row or to the owner's direction. An untraced change is surfaced, not failed: plans miss things.
6. **`skill-writing`**: when a Skill and a script change together, read the prose against the script at each decision point.

**Notes.** Not ported: the validator's ten-dimension report, its evidence line and checklist; Robot's report and verdict forms come from the outcome contract. Its "only certain issues" rule is already `giving-review` step 6.

### G17. Testing Skill changes (moved)

Moved to the [Skill testing](../../roadmap/skill-testing.md) Project, which restores superpowers' testing method to `skill-writing` ahead of this Project. The comparison's idea (an `evals.md` beside each skill, with the case to catch, the edge case and the wrong trigger) is covered there by scenarios kept as `case.yaml` cases.

### G18. Judging a UI change from its screenshots (low-medium)

**Today.** `README.md` → Visual record runs the Playwright harness in `platform/ui` and publishes before-and-after images; `visual-design` step 3 and `pull-request` step 2 say to capture them and embed the URLs. No Skill says to *read* the captured images or to check the browser console (`rg -i console` over the Skills finds nothing).

**Source.** `r-dev-ui-validator/SKILL.md`: never pass without reading a screenshot; check console errors and page errors (not warnings); a fresh screenshot each round; discover the start command from the README; a missing Playwright is a hard error, not a skip; at most two rounds, then escalate. Visual checklist: nothing overlapping or clipped, no broken images or placeholder text, text legible and fitting, layout as expected.

**Change.** A short discipline Skill `ui-verification` (and an entry in `SKILL_NAMES`), loaded by `execute` through `visual-design` or `pull-request` when a change touches `platform/ui` or another client. A lens inside `giving-review` is the alternative (§8).

**Draft wording.**

> After a UI change, capture the screenshots (README → Visual record), then read each image captured in this round and check the run for console errors and page errors. A claim about the UI names the image and what it shows. A missing browser or harness fails the Step; it is not skipped. At most two rounds of fix and re-capture, then flag what remains.

**Notes.** The harness does not surface console errors today: `rg -i "console|pageerror"` over `platform/ui/e2e/` finds nothing. The Task adds a listener in `visual.spec.ts` that fails the run on a console error or page error, so the Skill can rely on it rather than ask a Session to watch a browser.

## 7. Not worth porting

- **Routing** (`r-dev-route`, `stage-map.md`): the Manager chooses the Step.
- **Pull-request loop plumbing** (`r-dev-pr-babysit`, `-monitor`, `-fix-ci`, `-resolve-feedback`, `-address-thread`): `pull-request` step 8 and `receiving-review` cover the loop.
- **Host and runtime plumbing** in `r-dev-plan` (host detection, subagent discovery, plan-author fallback).
- **Fibery, Notion and domain-expert integrations** in `architect-tech-design`: port the method (G3, G5, G7), not the integrations.
- **State files and session logs** (`state.md`, `scratchpad.md`, resume modes): they stand in for a durable project record, which Robot's working documents and review ledger already are.
- **Interactive checkpoints** (ask which behaviours to test, confirm decomposition, approve before authoring): Robot's Steps decide, record and flag.

## 8. Baseline scenarios from a known outcome

The agentic review design (`docs/projects/agentic-review/design.md` §9, "As built") records what its design missed and the build found. That gives the design items scenarios with a known answer: redo the relevant design section with today's Skills, and see which misses it anticipates, as a spike request or a stated requirement.

| Missed by the design, found while building | Item that should catch it |
|---|---|
| pi-subagents parses frontmatter with its own parser, not YAML, so no lens loaded | G4 |
| `agentScanDirs` resolves against pi's working directory, not the settings file | G4 |
| A branch under review can supply its own reviewer's lenses | G7 (security), G9 (seams) |
| A private agent directory breaks authentication, and the model silently changes | G4, G9 |
| A model written into an agent file is not configurable | G8 |
| Mutation testing cannot run in this repository | G3 |

## 9. Open choices for the Project design

| # | Choice | Options | Proposed |
|---|---|---|---|
| 1 | How large `design-writing` may grow. If every design item survives its baseline, about 4–5 KB is added to a 2.5 KB Skill. | Keep all in `SKILL.md` (like `giving-review`, 6.2 KB); or keep the method in `SKILL.md` and move the conditional checklists (flows, data, seams, rollout) to a supporting file beside it that the Skill names. | Decide after the baselines; split only if it passes about 6 KB after a trim. |
| 2 | UI judgement: a Skill or a lens (G18). | A discipline Skill loaded at capture time; or a UI lens in `giving-review`. | A discipline Skill: the author must read the images before pushing, and the reviewer then reads the claim. |
| 3 | Design-it-twice with subagents (G2). | Sequential by one author; or subagents with a new agent file. | Sequential. Revisit once validate Sessions launch lens subagents reliably. |
| 4 | Order relative to the Development app project. | Before its Tasks 3–5 (working documents, design Steps); or after. | Before: the Skill changes are text, and the design Steps then start from the better Skills. The spike Step names its asking kind, so it serves the Task design Step when that arrives. |
