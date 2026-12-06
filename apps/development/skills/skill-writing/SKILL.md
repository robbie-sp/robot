---
name: skill-writing
description: How to write, change and test one of Development's own Skills. Load when creating a Skill, editing a Skill, or when a Skill is not being chosen or followed.
---

The layout rules (location, name, frontmatter, limits) are in `README.md` → Skills; follow them, do not copy them into a Skill.

**What a Skill is.** Procedure for one trigger: the order of work and the stopping conditions. It does not restate a standard; it refers to the standard's Skill or document by name. One trigger per Skill; if it has two, it is two Skills.

**Two kinds.** A Step Skill (`task-design-plan`, `execute`, `validate`, `cleanup`, `project-design-plan`) is the order of work for one kind of Step; a Step loads exactly one. A discipline Skill (`plan-writing`, `receiving-review`, `verification` and the rest) is one way of working that a Step Skill, or the owner, loads at a named point. A Step Skill names disciplines and never restates them; a discipline Skill never names a Step Skill.

**The `description`** says what the Skill does and when to load it. It does not summarise the procedure: a model that reads a summary may follow it instead of loading the Skill. Keep the Skill to one screen.

**Test every new Skill and every edit before it lands**: the test shows the change works as intended. Do not stop to describe the process: run it yourself. Lines already in a Skill need no tests of their own, and a line needs no failing baseline to exist. The commands, the case file and the counts are in [testing.md](testing.md).

1. **Scenario.** Write the scenario as a case (`apps/development/evals/<case>/case.yaml`). Run it with the change, at least five fresh runs, and quote each failure exactly.
2. **Smallest wording** for the failures seen, then rerun the scenario. Close each new loophole and rerun.
3. **Micro-tests** of wording: five or more fresh runs per variant, against a control, reported as counts ("4 of 5"). Read every flagged run yourself; variance is a result, and a split count means more runs.
4. **Pressure scenarios** for a rule-based Skill, with the pressures an unattended Session feels.
5. **Match the form to the failure**: a prohibition for a rule broken under pressure, a recipe for wrong-shaped output, a required slot for a missing element, a conditional on something observable for conditional behaviour. No nuance clauses; an exemption clause does not scope.
6. **Bulletproof** (excuse table, red flags) only where a run shows a rule broken under pressure: [bulletproofing.md](bulletproofing.md).

If a nested run cannot start, stop and ask the owner to run the scenario attended; never edit the Skill untested. The pull request reports each scenario's with-change result and run count, and its baseline where one was run, as `pull-request` says.

**When a Skill changes**, update the Skills that refer to it by name. When one is renamed, rename every use. Refer only to Skills that exist.
