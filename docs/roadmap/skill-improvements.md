# Skill improvements

## Outcome

Development's design Steps have a method, not only a checklist. A Task design is grounded in the code it changes, compares real alternatives for a new boundary, walks each new flow end to end, checks itself before the gate and says what is still open. When it turns on an unknown that reading cannot settle, a spike Step finds the answer and hands it back. Plans hand off interfaces and assumptions explicitly, tests are written to catch a named break, and a UI change is judged from its screenshots. Every change was shown to be needed by a baseline run, and shown to work by the same run afterwards.

Today (checked 2026-12-05) `design-writing` lists what a design covers, and `architecture` reviews the shape only once the code exists. The candidate changes come from a comparison with the owner's more mature `tasks` project. The detail, the decisions taken and each candidate's draft wording are in the [notes](../projects/skill-improvements/notes.md); item numbers G1–G18 refer to them.

## Scope

**In:**
- Baseline runs for every candidate (G1–G16, G18), by the method `skill-writing` holds after [Skill testing](skill-testing.md).
- Edits, for the candidates whose baseline fails, to `design-writing`, `architecture`, `judgement`, `giving-review`, `plan-writing`, `document-standards`, `test-first`, `correctness`, `code-standards` and `skill-writing`. Also, by reference only, to `task-design`, `task-design-plan`, `project-design` and `project-design-plan`, and a new discipline Skill `ui-verification` with a console-error listener in the Playwright harness.
- The spike Step: a `spike` Step kind on `build` Tasks, its Step Skill, its outcome, the Manager's handling, and two tests.

**Out:** (with the project that owns each item)
- The testing method for Skill changes: Skill testing, which comes first.
- An independent design-review Step before `accept_task_design` or `accept_project_design`: [Development app](development-app.md), whose Tasks 4–5 add the design Steps. This project raises it as a flag.
- Project-level spikes, which need the Project design Step: Development app Task 5.
- Re-auditing the other Skills trimmed from superpowers: later work, using what these baselines show.
- Step prompts other than the spike's: Development app Task 11.

## Depends on

- **Skill testing**, for the method every edit here is tested by. Hard dependency.
- **Standards and Skills foundation** and **Agentic review**, for the Skills, the lens form and the eval case shape. Landed.

## Can run in parallel with

Core completion and Operations: neither touches `apps/development/skills/`, `evals/` or the Manager. Development app Tasks 4–5 wire `task-design` and `project-design` into the manifest; Task 2 here edits those Skills' text and Task 3 the manifest, so the two coordinate, ideally with this project first.

## Proposed Tasks

Each one pull request, in order.

1. **Baselines.** Run each candidate's scenarios with today's Skills, including the agentic review's known misses (notes §8). Record which fail, with the agent's words quoted, in the Project design, and keep the scenarios as eval cases. No Skill text changes. This decides what Task 2 contains.
2. **Skill edits.** One bundled pull request for every candidate whose baseline failed, each run again with the change. The form of each edit follows the failure seen.
3. **Spike Step.** `spike` declared last in the `build` Task type, the `spike` Step Skill, the spike outcome, the Manager starting spike Steps on a planning Step's request and rerunning that Step with the findings, the spike prompt, and two tests. Also `design-writing`'s rule for when to ask for a spike, tested like any other edit.

The Project's closing Task follows as usual.

## Done when

- The Project design records each candidate's baseline result, and every candidate is either dropped (no failure) or changed and shown to work by the same scenarios.
- A planning Step on a Task that turns on how a library behaves asks for a spike. The Manager runs the spike Step and reruns the planning Step with its findings, which appear under the design choice they inform. No pull request is opened by the spike.
- `platform/check` passes, including the two spike-loop tests.
- A search finds no rule stated in two Skills, and every new Skill is cited where it is loaded.
- Development specification §3 and §8 and architecture §2 and §4 describe the spike Step and the new Skills.
- The independent design-review Step is a flag answered by the owner.

## Risks and open questions

- **The bundle is large.** Task 2 may change a dozen Skills in one pull request. Mitigation: the baselines will drop some candidates, and each edit carries its own before-and-after result for the reviewer.
- **Skill growth.** If every design candidate survives, `design-writing` roughly triples. Mitigation: the notes' open choice 1 decides after the baselines whether checklists move to a supporting file.
- **Spike limits are soft.** "At most two per design" is Skill wording, with no code to stop a third. Accepted for now.
- **The manifest list stops reading as pure order.** `spike` is declared last so that Core allows it, though it never runs in sequence. A comment says so. A Core notion of on-demand Steps waits for a second such Step.
- **Push rights in a spike.** A spike Session can push. The rule against it is in the Skill, and the Manager rejects a spike outcome that names a pull request.
- **Cost.** Baselines and with-change runs for about seventeen candidates add up. Skill testing's proof measures the cost per run first.
- **The source is out of reach.** Sessions cannot read the `tasks` repository. The notes carry each idea's wording and its source file.
