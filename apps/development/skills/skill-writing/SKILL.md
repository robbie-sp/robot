---
name: skill-writing
description: How to write, change and test one of Development's own Skills. Load when creating a Skill, editing a Skill, or when a Skill is not being chosen or followed.
---

The layout rules (location, name, frontmatter, limits) are in `README.md` → Skills; follow them, do not copy them into a Skill.

**What a Skill is.** Procedure for one trigger: the order of work and the stopping conditions. It does not restate a standard; it refers to the standard's Skill or document by name. One trigger per Skill; if it has two, it is two Skills.

**The `description`** says what the Skill does and when to load it. It does not summarise the procedure: a model that reads a summary may follow it instead of loading the Skill.

**Keep it short**: one screen where possible. Drop persuasion and long examples; keep the steps.

**Test it.** Give a fresh `pi -a -p` session, started at the repository root, a task that should trigger the Skill, and check that it chose the Skill and followed it. When changing a Skill that misbehaves, first write the case where it misbehaves and see it fail, then change the Skill and see it pass. `platform/check` validates names, frontmatter and links.

**When a Skill changes**, update the Skills that refer to it by name. When one is renamed, rename every use. Refer only to Skills that exist.
