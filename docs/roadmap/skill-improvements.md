# Skill improvements

## Outcome

Development's design Steps have a method, not only a checklist. A Task or Project design is grounded in the code it changes, answers its load-bearing unknowns with evidence, compares real alternatives for a new boundary, walks each new flow end to end, checks itself before the gate and says what is still open. Plans hand off interfaces and assumptions explicitly, tests are written to catch a named break, and a UI change is judged from its screenshots. Each Skill change lands with eval cases, so later changes can be checked against it.

Today (checked 2026-12-05) `design-writing` lists what a design covers and `architecture` reviews the shape only once the code exists. The review side is strong, from the agentic review Project. The detail, each item's draft wording, and the corrections to the comparison these notes came from are in the [notes](../projects/skill-improvements/notes.md); item numbers G1–G18 below refer to them.

## Scope

**In:**
- Changes to discipline Skills in `apps/development/skills/`: `design-writing`, `architecture`, `judgement`, `giving-review`, `plan-writing`, `document-standards`, `test-first`, `correctness`, `code-standards`, `skill-writing`.
- Changes to Step Skills by reference only: `task-design`, `task-design-plan`, `project-design` (design self-review, the open-questions line), `project-design-plan` (sizing).
- New discipline Skills `spike` and `ui-verification`.
- Eval cases for each change in `apps/development/evals/`, and the deterministic test generalised to check them.
- A console-error listener in the Playwright harness, so `ui-verification` can rely on it.

**Out:** (with the project that owns each item)
- An independent design-review Step before `accept_task_design` or `accept_project_design`: [Development app](development-app.md), whose Tasks 4–5 add the design Steps. This project raises it as a flag.
- The eval runner, the fixture format and model-graded cases: [Knowledge, Evals, Ratchet and Learnings](knowledge-evals-ratchet-learnings.md). Cases here follow today's `case.yaml` shape and move with it.
- Step prompts: Development app Task 11.
- Making mutation testing work (README → Deep checks): no project owns it yet.

## Depends on

- **Standards and Skills foundation**, for the Skills and their layout. Landed.
- **Agentic review**, for the lens form, the Known-pitfalls loop and the eval case shape. Landed.

## Can run in parallel with

Core completion and Operations, from the start: neither touches `apps/development/skills/` or `evals/`. Development app Tasks 4–5 wire `task-design` and `project-design` into the manifest; Task 6 here edits those Skills' text, so the two coordinate, ideally with this project first.

## Proposed Tasks

Each one pull request, in order. Tasks 2–6 all edit `design-writing` and stack; Tasks 8 and 10 can go any time after Task 1.

1. **Eval cases for Skill changes (G17).** `skill-writing` asks for cases with each lens or procedure change; the case test discovers cases and checks non-review ones. First, so every later Task lands with its cases.
2. **Ground the design and add `spike` (G3, G4).** Step 0 in `design-writing`, the new Skill, and `judgement` pointing to it. The highest-value change.
3. **Interfaces and the architecture lens (G1, G2, G8).** Depth questions and option provenance for interfaces, design-it-twice for a new boundary, `architecture` checks 8–9.
4. **The design's result (G7, G9, G14).** Security, performance and observability requirements; Today-versus-After; flows, stored data and seams walked; rollout where live state changes.
5. **Open questions, decision labels and how a design reads (G6, G11, G12, G13).** The open-questions line, owner versus technical choices, assumptions and limitations, proportion, and the prose rules in `design-writing` and `document-standards`.
6. **Design self-review (G5).** A Design mode in `giving-review`, run by the three design Step Skills before they report. Raises the independent design-review Step as a flag.
7. **Plan format and Project sizing (G10, G11).** File map, consumes, produces and retires, assumption exits and steering summary in `plan-writing`; the sizing rules move into `project-design-plan`.
8. **Test quality (G15, G16).** Name the break, mental mutation, mirror assertions, change detectors, assertions on mocks, and the assertion-drop method in `test-first`.
9. **Mechanical review checks (G16).** Path renames in `correctness`, superseded code and unjustified suppressions in `code-standards`, two-way plan coverage in `giving-review`. After Task 7, which adds the file map.
10. **UI verification (G18).** The `ui-verification` Skill and the harness's console-error listener.

The Project's closing Task follows as usual.

## Done when

- Every Skill named in Scope carries its change, and `platform/check` passes with an eval case for each changed lens or procedure, discovered by the case test.
- A search finds no item's rule stated in two Skills, and every new Skill is cited by name where it is loaded.
- A Task design written by a fresh pi session with the changed Skills, on a Task that resembles existing code, names its precedent, records an evidence-backed answer or flagged assumption for each open question, and ends with the open-questions line. The owner compares it with one written before.
- A UI change's pull request names each screenshot it relied on, and a page error fails the harness run.
- Development specification §8 and architecture §4 list `spike` and `ui-verification` among the discipline Skills.
- The independent design-review Step is a flag answered by the owner, not an open question in these notes.

## Risks and open questions

- **Skill growth.** The design items roughly triple `design-writing`. Mitigation: the drafts are short and most items are conditional ("or none"); the notes' open choice 1 decides whether checklists move to a supporting file.
- **Overhead on small Tasks.** More prompts can mean longer designs for small changes. Mitigation: every new requirement allows a one-line "none", and the proportion rule (G11) says cut prose before contracts.
- **Benefit is unmeasured.** Cases check that a Skill states a rule, not that Sessions follow it, until the Knowledge runner exists. Mitigation: the owner's trial in the done-when, and owner review of each Skill pull request.
- **Drift with the Development app.** Its Tasks 3–5 move working documents and add the design Steps. The open-questions line and the design mode do not depend on where documents are stored; order this project first where possible.
- **Subagents.** Validate Sessions did not launch lens subagents reliably at first (agentic review, as built). Design-it-twice therefore defaults to one author writing two designs in turn.
- **The source is out of reach.** The comparison was made against the owner's `tasks` repository, which Sessions cannot read. The notes carry each idea's wording and its source file so nothing depends on reaching it.
