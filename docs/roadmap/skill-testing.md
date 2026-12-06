# Skill testing

## Outcome

Every new Skill and every Skill edit is tested before it lands, by the method of superpowers' `writing-skills` (`github.com/obra/superpowers`, MIT). When superpowers was copied in, `skill-writing` kept the idea and dropped the method: 16.7 KB plus a 12.6 KB testing reference became one paragraph, and Skill edits land untested.

## The method to restore

1. **Baseline first.** Run the scenario without the change and quote each failure exactly. If the no-guidance control does not fail, there is nothing to fix: write no guidance.
2. **Smallest wording** that addresses the failures seen, then the same scenario with the change. Close any new loophole and rerun.
3. **Micro-tests** check wording: five or more fresh runs per variant, always against a control. Read every flagged result yourself, and treat variance as a measure.
4. **Pressure scenarios** for rule-based Skills (`test-first`, `verification`, `debugging`, `judgement`, `receiving-review`), using pressures an unattended Session feels: the last allowed round, a red check it did not cause, owner feedback against the plan, a long context.
5. **Match the form to the failure.** Use a prohibition only for a rule broken under pressure, a recipe for wrong-shaped output, a required slot for a missing element, and a conditional on something observable for conditional behaviour. No nuance clauses; exemption clauses do not scope.
6. **Bulletproofing** (excuse tables, red flags) only where a baseline shows a rule broken under pressure.

## Scope

**In:**
- `skill-writing` holds the steps above in about a screen. The testing detail and bulletproofing go in supporting files beside it, adapted from superpowers' references and not copied whole.
- Scenarios are kept as cases in `apps/development/evals/<case>/case.yaml`, and `test_lens_eval_cases.py` discovers cases instead of listing them.
- A pull request that changes a Skill reports, for each scenario, the baseline result, the with-change result and the number of runs.

**Out:**
- The other Skills trimmed from superpowers: [Superpowers gap analysis](superpowers-gap-analysis.md).
- A model-graded runner for the cases: [Knowledge, Evals, Ratchet and Learnings](knowledge-evals-ratchet-learnings.md).

## How scenarios run

pi-subagents children load Skills from the Development package, not the worktree, which was the agentic review's fix for a branch supplying its own reviewer's lenses. They would test the deployed Skill, not the edit. A nested `pi -p --no-skills … --skill <worktree>/apps/development/skills/<name>` can test the edit, but it has not been tried from inside a Session. The Task proves it first:
- it authenticates without a prompt;
- the child sees only the named Skill;
- the cost per run is known.

If the proof fails, the owner runs the scenarios in an attended session, with the same method.

## Proposed Tasks

1. **Restore Skill testing.** The proof, recorded in the design section; then `skill-writing` and its supporting files and the case test. `skill-writing` is tested by its own method: asked to edit a Skill, a fresh session runs a baseline first, unprompted.

## Done when

- A fresh pi session asked to edit a Skill, and not told to test it, runs a baseline before editing and reports both results.
- `platform/check` passes.
- Development implementation decisions §2 records that `writing-skills` was restored with its testing method.

## Risks

- **Cost.** At least five runs per variant adds up. The proof's cost figure decides whether every edit gets full scenarios or only micro-tests.
- **Containers.** [Session isolation](session-isolation.md) Task 3 moves Sessions into containers, and its profile must keep nested `pi -p` possible.
- **Nondeterminism.** Results are reported as counts ("4 of 5"), never as a plain pass.
