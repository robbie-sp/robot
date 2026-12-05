# Skill improvements

Recommended changes to Development's Skills in `apps/development/skills/`, by Skill. They come from a comparison, made on 2026-12-05, with the Skills of the owner's more mature `tasks` project, and were checked against this repository on the same date. The biggest gap is at the design stage. Today `design-writing` lists what a design covers, and `architecture` reviews the shape only after the code exists.

Related projects: [Spike](spike.md) adds the spike Step and its Skill; [Skill testing](skill-testing.md) says how each change is tested; [Superpowers gap analysis](superpowers-gap-analysis.md) compares the Skills with the superpowers originals they were trimmed from.

## New Skill

| Skill | Purpose | Priority |
|---|---|---|
| `ui-verification` | After a UI change: read each screenshot captured this round; fail on a console error or page error; capture fresh each round; a missing harness fails the Step instead of being skipped; at most two rounds of fix and re-capture, then flag what remains. `visual-design` and `pull-request` load it. The harness reports no console errors today, so a listener is added to `platform/ui/e2e/visual.spec.ts`. | Low-medium |

## Updated Skills

### `design-writing` (high)

- **Ground first.** Before proposing anything, find the nearest existing component doing the same kind of work and read it. Classify it as direct precedent, adjacent, a counterexample, or none found, and say what is reused and what is not. Every file or function the design names has been opened; any other name is marked as an assumption. Existing code is not a requirement.
- **Requirements** include security, performance and observability, each filled in or saying "none".
- **Assumptions and accepted limitations.** Each load-bearing assumption says how it is verified or what happens if it is wrong. Each accepted limitation says its consequence and who will deal with it.
- **Options.**
  - A new interface or component boundary is designed at least twice, under opposing constraints: the smallest interface that works, and the interface that suits the most frequent caller.
  - Each recorded choice is marked **owner** (only the owner changes it) or **technical** (revisable on new evidence, as a stated departure).
- **The result**:
  - starts with a Today-versus-After table or diagram;
  - **interfaces**: can it have fewer methods or parameters? Can more hide behind it? Is it a pass-through? An interface that needs everything mocked to be tested is too coupled. Every option it exposes traces to a requirement, not to an existing enum;
  - **a new flow**: one concrete run from input to output, naming the owner of each hop and what happens when it fails;
  - **new stored data**: who writes it, who reads it, how it changes or ends. A field no reader uses is removed;
  - **a new seam**: the producer, the consumer, the contract, who owns its failure, and whether a reference is pinned or floating;
  - **rollout**, where stored data, a running service or a shared interface changes: the order of steps, why each is safe, how to undo it.
- **Out of scope**: each deferral names the seam kept now and what would reopen it.
- **Form.**
  - The first line is `Open questions that block planning: none | <list>`.
  - The design opens with the problem, then the insight, then the scope. Assumptions are labelled as assumptions.
  - Its length follows the number of contracts it states.
- **Before finishing**: the design contradicts none of the evidence it cites, and a Task design departs from its Project design only with a stated reason.

### `architecture` (high)

- **Check 8, a shallow or leaky module**: a signature as complex as its body, a wrapper that only forwards, or a caller that must know an internal detail.
- **Check 9, two modules that change together**: a rule, constant or format held in both.
- Neither check applies where the architecture documents or the Task's accepted design settle the shape.

### `plan-writing` (medium)

- A **steering summary** at the top: one line per step, and what might need redirecting.
- A **file map** before the steps: path, action, responsibility. A new abstraction names the requirement that needs it, or the existing pattern it follows.
- **Each step** says what it *consumes*, what it *produces* (and which later step uses it), and which risk or assumption it *retires*.
- **Each assumption** says what to do if it is wrong.
- **Before finishing**: scan for "TBD", "TODO", "later", "handle errors", "add validation" and "similar to step N"; check that each name, signature and path is spelled the same in every step.

### `project-design-plan` (low-medium)

- Holds the Task sizing itself. Step 3 today says to load `plan-writing` for sizing, and `plan-writing` has none.
- A Task touches about one to three files in one component, and its description fits a short paragraph.
- Split by capability, not by technical layer.
- The riskiest Task goes first, and so does one that would be harder to reverse later. Tasks that can stack are marked.

### `task-design`, `task-design-plan`, `project-design` (medium)

- Each runs a design self-review (`giving-review`, Design mode) before reporting.
- `task-design-plan` writes `### Plan` only when the open-questions line says none.

### `giving-review` (medium)

- **A Design mode**: run on a design document with no diff. The lenses are intent, architecture, security and tests (is each requirement checkable). There is no verdict, only findings for the author. Keep the three existing mode names and the nine step titles, which `test_skill_layout.py` checks.
- **Intent lens**, once plans have a file map: every row has a change in the diff, and every change traces to a row or to the owner's direction.
- The independent design-review Step before a design gate is for the [Development app](development-app.md) project, which adds the design Steps. This project raises it as a flag.

### `test-first` (medium)

- **Cycle.**
  - Before the test body, name the production change that would make the test fail. If the only answer is a deliberate decision, such as a constant or a message, test the behaviour instead.
  - Before finishing, mentally change a constant, a branch, a return value and a check: a test must fail for each. Mutation testing does not run in this repository yet, so this is the only mutation check.
- **Do not**: compute an expected value with the code under test; assert on a mock; write all the tests before any code.
- **Lens**: add mirror assertions, change detectors (a constant's value or a message's exact wording), and assertions on a mock. To find a weakened test, look for removed `assert` lines with no replacement nearby.

### `correctness` (low-medium)

- Check 5, for a moved or renamed path: search the joined literal (`"old/dir"`), each segment as its own string (`ROOT / "old" / "dir"`), and `parents[n]` depth. This repository builds paths that way.

### `code-standards` (low-medium)

- **Lens check 4**: for anything the diff renames or replaces, search for remaining references. None outside the diff means the old code is dead; a shim that is still called is not.
- Drop "a commented-out block" and "a debug print" from check 4: ruff already reports them (ERA001, T201).
- **Lens**: a specific `# noqa: CODE`, `# pyrefly: ignore` or `cast` the Task does not justify. ruff already reports the blanket forms.

### `document-standards` (low)

- **How to apply**: remove agent-shaped prose, meaning staged openers, fake contrasts, objections nobody raised, forced lists of three, inflated words ("crucial", "robust", "seamless", "leverage") and decorative bold. Never change a fact, code span, path or number while shortening.

### `skill-writing` (low)

- List every Step Skill. Today the list omits `task-design` and `project-design`.
- When a Skill and a script change together, read the prose against the script at each decision point.

## Not recommended

Routing skills (the Manager chooses the Step), pull-request loop plumbing (`pull-request` covers it), host and tracker integrations, multi-session state files, and interactive checkpoints (Steps decide, record and flag instead).

## Proposed Tasks

1. **Skill updates.** Every change above in one pull request, with `ui-verification` and the harness listener. Each change is tested as [Skill testing](skill-testing.md) says, and a change whose baseline shows no failure is dropped.

## Done when

- Each Skill above carries its change, or the pull request says why the change was dropped.
- `platform/check` passes.
- Development specification §8 and architecture §4 list `ui-verification`.
