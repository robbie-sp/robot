---
name: skill-writing
description: How to write and change one of Development's own Skills. Load when creating a Skill, editing a Skill, or when a Skill is not being chosen or followed.
---

The layout rules (location, name, frontmatter, limits) are in `README.md` → Skills; follow them, do not copy them into a Skill.

**What a Skill is.** Procedure for one trigger: the order of work and the stopping conditions. It does not restate a standard; it refers to the standard's Skill or document by name. One trigger per Skill; if it has two, it is two Skills.

**Two kinds.** A Step Skill (`task-design-plan`, `execute`, `validate`, `cleanup`, `project-design-plan`) is the order of work for one kind of Step; a Step loads exactly one. A discipline Skill (`plan-writing`, `receiving-review`, `verification` and the rest) is one way of working that a Step Skill, or the owner, loads at a named point. A Step Skill names disciplines and never restates them; a discipline Skill never names a Step Skill.

**The `description`** says what the Skill does and when to load it. It does not summarise the procedure: a model that reads a summary may follow it instead of loading the Skill. Keep the Skill to one screen.

**Every rule has a source.** Write a rule only where there is evidence for it: a failure seen in a Session, a review or a test run, a practice taken from another project or tool, or experience. No rule "just in case". The pull request names the source of each rule it adds or changes, as `pull-request` says.

**Match the form to the problem**: a prohibition for a rule broken under pressure, a recipe for wrong-shaped output, a required slot for a missing element, a conditional on something observable for conditional behaviour. No nuance clauses; an exemption clause does not scope.

**A rule that must always hold goes in a check.** A model ignores a sentence some of the time. Where a test, the check or a harness hook can fail on the breach, put the rule there, and let the Skill point to it.

**Test a Skill** where the evidence is unclear, to choose between wordings, or to see whether it is chosen and followed: [testing.md](testing.md). A test is a tool, not a gate.

**Bulletproof** (excuse table, red flags) only a rule there is evidence of being broken under pressure: [bulletproofing.md](bulletproofing.md).

**When a Skill changes**, update the Skills that refer to it by name. When one is renamed, rename every use. Refer only to Skills that exist.
