# Skill testing

## Outcome

Every new Skill and every Skill edit is tested before it lands, as superpowers' `writing-skills` teaches. A baseline run without the change shows the failure, the smallest wording fixes it, and the same scenarios show the fix. The Skill's form is matched to the failure seen. Guidance that no baseline shows a need for is not written. Each pull request that changes a Skill reports what was run and what happened.

Today `skill-writing` kept only one paragraph of that method, and Skill edits land untested. The detail, the decisions taken and the adaptation to Robot are in the [notes](../projects/skill-testing/notes.md).

## Scope

**In:**
- `skill-writing` restored with superpowers' testing method: the baseline-first cycle, the stop when the control shows no failure, micro-tests against a control, pressure scenarios for discipline Skills, and matching the form to the failure.
- Supporting files beside `skill-writing` for the testing method and for bulletproofing, adapted from superpowers' references.
- A proof that a Development Session can run nested `pi -p` with explicit Skill paths, so an edit is tested from its own branch.
- Scenarios kept as eval cases in `apps/development/evals/`, and the case test generalised to discover them.

**Out:** (with the project that owns each item)
- Re-auditing the other Skills trimmed from superpowers: later work, driven by the baselines in [Skill improvements](skill-improvements.md).
- The improvements themselves: Skill improvements.
- A model-graded runner for the cases: [Knowledge, Evals, Ratchet and Learnings](knowledge-evals-ratchet-learnings.md).

## Depends on

Standards and Skills foundation (landed), for `skill-writing` and the Skill layout.

## Can run in parallel with

Everything except Skill improvements, which waits for it. It touches only `apps/development/skills/skill-writing/`, `apps/development/evals/` and the case test.

## Proposed Tasks

1. **Restore Skill testing.** First the nested `pi -p` proof, recorded in the design section. Then `skill-writing` and its supporting files, the case test generalised, and `skill-writing` tested by its own method. One pull request.

The Project's closing Task follows as usual.

## Done when

- A fresh pi session asked to edit a Skill, and not told to test it, runs a baseline before editing and reports baseline and with-change results.
- The design section records the proof: nested `pi -p` from a Session authenticates, sees only the named Skill, and has a measured cost per run.
- `skill-writing` is about a screen long, with the method in files beside it, and `platform/check` passes with the case test discovering cases.
- Development implementation decisions §2 records that `writing-skills` was restored with its testing method.

## Risks and open questions

- **Nested pi in an unattended Session is untried.** Auth, isolation and cost are unknown. Mitigation: the proof comes first, and the fallback is the owner running scenarios in an attended session, with the same method.
- **Cost.** Five runs per variant plus pressure scenarios add up across a Project. The proof's cost figure decides whether every edit gets full scenarios or micro-tests only.
- **Containers.** Core completion Task 5 moves Sessions into containers, and its profile must keep nested `pi -p` possible.
- **Nondeterminism.** Five runs show a tendency. Results are reported as counts ("4 of 5"), never as a plain pass.
