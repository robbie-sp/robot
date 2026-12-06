# Skill improvements

Recommended changes to Development's Skills in `apps/development/skills/`, by Skill. They come from a comparison, made on 2026-12-05, with the Skills of the owner's more mature `tasks` project, and were checked against this repository on the same date.

The largest change is a fixed template for a Task's design and plan (Goal, Outcomes, Steer, Design, Execution plan), held by `plan-writing`. Today a Task section is just `### Design` and `### Plan`, with no fixed parts. The rest adds a method to design work: today `design-writing` lists what a design covers, and `architecture` checks the shape only after the code exists.

Related projects: [Spike](spike.md) adds the spike Step and its Skill; [Skill testing](skill-testing.md) says how each change is tested; [Superpowers gap analysis](superpowers-gap-analysis.md) compares the Skills with the superpowers originals they were trimmed from.

## Summary

| Skill | Change | Priority |
|---|---|---|
| `plan-writing` | Holds the Task template; a stronger Execution plan | High |
| `design-writing` | Fills the template's Design; grounding, interfaces, flows, data, seams | High |
| `architecture` | Two checks: shallow modules, modules that change together | High |
| `task-design`, `task-design-plan` | Write the template's sections; design self-review | Medium |
| `project-design` | Design self-review | Medium |
| `giving-review` | A Design mode; plan coverage both ways | Medium |
| `test-first` | Name the break; mental mutation; three new lens checks | Medium |
| `project-design-plan` | Task sizing and decomposition | Low-medium |
| `correctness` | Path renames | Low-medium |
| `code-standards` | Superseded code; unjustified suppressions | Low-medium |
| `ui-verification` (new) | Judge a UI change from its screenshots | Low-medium |
| `document-standards` | Remove agent-shaped prose | Low |
| `skill-writing` | Complete the Step Skill list; check prose against scripts | Low |

## `plan-writing`: the Task template (high)

**Today.** A Task's section has `### Design` (from `design-writing`) and `### Plan` (from `plan-writing`). Neither has fixed parts, so the owner hunts for what to check and where to steer. The plan's only rules are small ordered steps, each with its test, and no full code.

**Change.** `plan-writing` holds one template for a Task's section, and each Step fills its part:

```markdown
## Task <n>: <title>

### Goal
One or two sentences: what changes, for whom, and why.

### Outcomes
- Observable behaviour when done, checkable by someone who did not build it.
- …

### Steer
- **Uncertain:** what is not known, what rests on it, and what happens if it is wrong.
- **Judgement call:** the choice, the alternatives rejected, and why. Marked owner or technical.
- **Open question:** what the reader is asked to decide. Marked "blocks the plan" where it does.

### Design
A Today-versus-After diagram or table, then only the parts that change:
architecture, user flows, UI, code interfaces, stored data, failure behaviour.

### Execution plan
A file map, then ordered steps, then how each Outcome is verified.
```

```mermaid
flowchart LR
  TD["Task design Step<br/>Goal, Outcomes, Steer, Design"] -->|accept_task_design| TP["Task plan Step<br/>Execution plan"]
  TP -->|accept_task_plan| EX["Execute<br/>As built, only on departure"]
```

Until the Task design Step exists (Development app Task 4), `task-design-plan` writes all five. Once working documents move into Development (Development app Task 3), Goal to Design is the Task design document and the Execution plan is the Task plan document.

**Rules for each section**, as draft wording:

> **Goal.** At most two sentences. What and why, never how.
>
> **Outcomes.** Three to seven bullets, each a behaviour someone can check without reading the code: what a user, the owner or a calling Session sees, or what the system does. "The owner sees each document version in the client" is an Outcome; "add a `version` column" is not. Where they apply, include a security, a performance and an observability outcome, or say there is no new one.
>
> **Steer.** What the reader can act on, and nothing else: areas of uncertainty, judgement calls made and open questions. This is what the owner reads first at a gate. A judgement call records the alternatives and the reason (Development specification §3); one with an obvious answer is left out. An uncertainty says what rests on it and what happens if it is wrong. "None" is a valid Steer. The Execution plan is written only when no open question blocks it.
>
> **Design.** Highly visual (`visual-design`): it opens with a Today-versus-After diagram or table, then has a part for each thing that changes. Architecture is a structure diagram, a user flow a flow or sequence diagram, UI a mockup or screenshot, and a code interface its signature before and after. Prose under each part is at most a few lines and carries only the reasoning. `design-writing` says how the content is worked out.
>
> **Execution plan.**
> - **A file map** first: each file created or changed, its action and its responsibility. A new abstraction names the requirement that needs it, or the existing pattern it follows; one with neither is removed.
> - **Steps** in order. Each says what it changes and which files, what it *consumes* from earlier steps, what it *produces* (and which later step uses it), its failing test first (`test-first`), and which uncertainty from the Steer it *retires*. Risky parts come first, and the thing works end to end as early as possible.
> - **Each assumption** says what the step does if it is wrong: take the alternative, or stop and flag (`judgement`).
> - **Verification** names, for each Outcome, how it is shown (`verification`).
>
> **Before finishing**: every Outcome has a step and a verification; no step builds what no Outcome asks for; no "TBD", "TODO", "later", "handle errors", "add validation" or "similar to step N"; every name, signature and path is spelled the same in every step.

## `design-writing` (high)

**Today.** Requirements, options, a sketch of the result (UI, key interfaces, architecture, failure behaviour), out of scope, then a check against the Task. Nothing says to read the existing code first, how to judge an interface, or how to show a flow or stored data.

**Change.** It says how to work out the template's Design, and feeds the Steer. The template's structure lives in `plan-writing`, and `design-writing` refers to it.

- **Ground first.** Before proposing anything:
  - find the nearest existing component doing the same kind of work, and read it;
  - classify it as direct precedent, adjacent, a counterexample, or none found, and say what is reused and what is not;
  - make sure every file, function or interface the design names has been opened. Any other name is an uncertainty in the Steer.

  Existing code shapes how the work is built, not what it must do.
- **A new interface or component boundary** is designed at least twice, under opposing constraints: the smallest interface that works, and the interface that suits the most frequent caller. Write each in turn and record what each gives up. The chosen one, with the rejected one, is a judgement call in the Steer.
- **Each interface** is checked:
  - can it have fewer methods or parameters?
  - can more complexity move behind it?
  - is it a pass-through whose body only forwards?
  - does it need everything around it mocked to be tested? Then it is too coupled.

  Every option it exposes traces to an Outcome or an owner decision; an existing enum or setting is not a reason to expose it.
- **A new flow** is walked once with a concrete input: the component that owns each hop, and what happens when that hop fails. A hop that cannot be named from the code is an uncertainty.
- **New stored data**: who writes it, who reads it and when, and how it changes or ends. A field nothing reads is removed.
- **A new seam between components**: the producer, the consumer, the contract, who owns its failure, and whether a reference is pinned or floating.
- **Rollout**, where stored data, a running service or a shared interface changes: the order of steps, why each is safe to ship alone, and how to undo it.
- **Out of scope**: each deferral names the seam kept now and what would reopen it.
- **Proportion**: a design is as long as the contracts it states. Cut repeated prose before a contract.
- **Before finishing**: the design contradicts none of the evidence it cites, and a Task design departs from its Project design only with a reason stated as a judgement call.

## `architecture` (high)

**Today.** Seven checks on a diff: fit with the documents, dependency direction, hidden boundary crossings, vocabulary, single responsibility, consistency with existing patterns, an abstraction with one use.

**Change.** Two new checks, as draft wording:

> 8. **A shallow or leaky module.** For each function, class or module the diff adds, compare its signature with its body. A signature as complex as its body, a wrapper that only forwards a call, or a caller that must know an internal detail (a field order, a sentinel value, a file layout) is a candidate. Evidence: the signature and body side by side, or the caller line that depends on the internal.
>
> 9. **Two modules that change together.** A rule, constant or format held in two modules, so that changing one without the other breaks behaviour, is a candidate. The fix is one owner.

Check 7 catches a layer with one use; check 8 catches a layer too thin to hide anything. Neither applies where the architecture documents or the Task's accepted design settle the shape.

## `task-design`, `task-design-plan`, `project-design` (medium)

**Today.** `task-design` writes `### Design`, `task-design-plan` writes `### Design` then `### Plan`, and `project-design` writes the Project design. None checks its own result before reporting.

**Change.**
- `task-design` writes Goal, Outcomes, Steer and Design. `task-design-plan` writes all five sections, and the Execution plan only when no open question in the Steer blocks it. Both refer to `plan-writing` for the template instead of naming `### Design` and `### Plan`.
- All three run a design self-review (`giving-review`, Design mode) as their last step before reporting, and fix what it finds.
- `execute` keeps writing "As built" under the Execution plan, only where the build departs from it.

## `giving-review` (medium)

**Today.** Its description says it reviews "a change, a pull request or a design", but its three modes (light, deep, self-review) and every step read a diff.

**Change.**
- **A Design mode**, run on a Task or Project design with no diff and no check run:
  - intent: each Outcome is delivered by something in the Design, and nothing in the Design is unasked for;
  - architecture: the Design against the architecture documents;
  - security: where the Design takes outside input;
  - tests: each Outcome is checkable;
  - Steer: each real choice is a judgement call, and each name the Design relies on was verified.

  There is no verdict, only findings for the author. Keep the three existing mode names and the nine step titles, which `test_skill_layout.py` checks.
- **Intent lens**, with the template's file map: every file-map row has a change in the diff, and every change traces to a row or to the owner's direction. A change that traces to neither is reported to the owner, not failed: plans miss things.
- An independent design-review Step before a design gate belongs to the [Development app](development-app.md) project, which adds the design Steps. This project raises it as a flag.

## `test-first` (medium)

**Today.** The cycle (failing test, see it fail, least code, tidy) and seven lens checks. The last check reads mutation output, but mutation testing does not run in this repository yet.

**Change.**
- **Cycle, before the test body**: name the production change that would make the test fail. If none comes to mind, or the only one is a deliberate decision (a constant, a message), test the behaviour that depends on it instead.
- **Cycle, a new last step**: before finishing, change in your head a constant, a branch, a return value and a check in the code you wrote. A test must fail for each realistic change: add the missing test, or remove the one that cannot fail.
- **Do not**: compute an expected value with the code under test or its helpers (use literals worked out by hand); assert on a mock; write all the tests before any code.
- **Lens, new checks**:
  - mirror assertions, where the expected value comes from the code under test;
  - change detectors, a test only a deliberate decision can fail, such as a constant's value or a message's exact wording;
  - an assertion made on a mock rather than on the component.
- **Lens check 3** (a weakened test) gains a method: in the diff, look for removed `assert` lines in test functions with no replacement on the lines added nearby.

## `project-design-plan` (low-medium)

**Today.** Step 3 sizes each Task to one pull request and says to load `plan-writing` for sizing, but `plan-writing` has none.

**Change.** The sizing lives in step 3:
- a Task touches about one to three files in one component, and its description fits a short paragraph;
- split by capability, not by technical layer, and two parts that can ship separately are two Tasks;
- the riskiest Task goes first, and so does one that would be harder to reverse later;
- mark Tasks that can stack.

## `correctness` (low-medium)

**Today.** Check 5 searches for a changed interface's old name and parameters.

**Change.** For a moved or renamed path, three searches:
- the joined literal (`"old/dir"`);
- each segment as its own string (`ROOT / "old" / "dir"`);
- parent depth (`Path(__file__).resolve().parents[n]`), checked by hand.

This repository builds paths that way, for example `test_skill_layout.py`.

## `code-standards` (low-medium)

**Today.** Lens check 4 (leftovers) lists dead code, commented-out blocks, debug prints and old names. ruff already reports commented-out code (ERA001) and prints (T201), against the lens's own rule.

**Change.**
- **Check 4**: for anything the diff renames, replaces or supersedes, search for remaining references. None outside the diff means the old code is dead. A back-compat shim that is still called is not dead; say it was checked. Drop the two items ruff reports.
- **A new check**: a specific `# noqa: CODE`, `# pyrefly: ignore` or `cast` that the Task does not justify. ruff already reports the blanket forms (PGH003, PGH004) and unused suppressions (RUF100).

## `ui-verification` (new, low-medium)

**Today.** The Playwright harness captures before and after screenshots (README → Visual record), and `visual-design` and `pull-request` put them in the description. No Skill says to look at them, and the harness does not report console errors.

**Change.** A short discipline Skill, loaded by `visual-design` and `pull-request` for a UI change, plus a listener in `platform/ui/e2e/visual.spec.ts` that fails the run on a console error or page error. Draft:

> After a UI change, capture the screenshots (README → Visual record), then read each image captured in this round. Check for overlapping or clipped elements, broken images, placeholder text, and text that does not fit. A claim about the UI names the image and what it shows. Capture fresh each round; never reuse an earlier image. A missing browser or harness fails the Step; it is not skipped. At most two rounds of fix and re-capture, then flag what remains.

## `document-standards` (low)

**Change.** A step under "How to apply them":
- remove agent-shaped prose: staged openers, fake contrasts, objections nobody raised, forced lists of three, inflated words ("crucial", "robust", "seamless", "leverage", "comprehensive") and decorative bold;
- lead each section with its conclusion;
- never change a fact, code span, path or number while shortening.

## `skill-writing` (low)

**Change.**
- List every Step Skill: the list today omits `task-design` and `project-design`.
- When a Skill and a script change together, read the prose against the script at each decision point.

## Not recommended

- Routing skills: the Manager chooses the Step.
- Pull-request loop plumbing: `pull-request` covers it.
- Host and tracker integrations.
- Multi-session state files: working documents and the review ledger hold that.
- Interactive checkpoints: Steps decide, record and flag instead.

## Proposed Tasks

1. **Skill updates.** Every change above in one pull request, with the harness listener. Each change is tested as [Skill testing](skill-testing.md) says, and a change whose baseline shows no failure is dropped.

## Done when

- A Task section written by `task-design-plan` has Goal, Outcomes, Steer, Design and Execution plan, as `plan-writing` describes them.
- Each other Skill above carries its change, or the pull request says why it was dropped.
- `platform/check` passes.
- Development specification §8 and architecture §4 list `ui-verification`.

## Open questions

- **Where the template lives.** In `plan-writing`, as proposed, `task-design` must also load `plan-writing` to get the first four sections, although it writes no plan. The alternative is that `design-writing` holds the template, and `plan-writing` holds only the Execution plan's rules.
- **The Project design.** Should it use the same template at its own altitude (Goal, Outcomes, Steer, Design, with no Execution plan)?
- **"Steer" is already a name.** The specification uses it for a `steer` flag and a Steer Note: a question the owner should answer now. One name per concept means either an open question in the Steer section that blocks the plan is also raised as a `steer` flag, so the owner can answer before the gate, or the section takes another name.
