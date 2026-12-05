# Superpowers gap analysis

## Outcome

A clear account of what Development's Skills dropped when they were trimmed from superpowers ([implementation decisions §2](../../context/development/implementation-decisions.md)), and a recommendation for each gap: restore it, or leave it out with a reason. The trimming was heavy, and the owner's view is that some of it went too far.

| Superpowers skill | Development Skill | Size then → now |
|---|---|---|
| brainstorming | `design-writing`, `project-design` | 15.2 KB → 4.6 KB |
| writing-plans | `plan-writing` | 10.3 KB → 1.5 KB |
| test-driven-development | `test-first` | 9.6 KB → 3.8 KB |
| systematic-debugging | `debugging` | 9.5 KB → 1.5 KB |
| receiving-code-review | `receiving-review` | 6.2 KB → 2.7 KB |
| verification-before-completion | `verification` | 3.6 KB → 1.7 KB |
| requesting-code-review | `giving-review` | 3.0 KB → 6.2 KB |

Sizes are of `SKILL.md` only. Superpowers' supporting files are not counted.

## Scope

**In:**
- For each pair above, read the superpowers skill and its supporting files at a pinned commit beside the Development Skill. List each idea that was dropped.
- For each dropped idea, recommend **restore** or **leave out**, with the reason. Reasons to leave something out include: it needs a person present (Steps run unattended), Core or another Skill already owns it, or it restates a standard.
- Write the result as one document, by Skill, in the form of [Skill improvements](skill-improvements.md). Where an idea is already among the Skill improvements recommendations, say so rather than repeat it.

**Out:**
- `writing-skills`: [Skill testing](skill-testing.md) restores it.
- Making the changes. The recommendations become a later project, tested as Skill testing says.

## Proposed Tasks

1. **Gap analysis.** The document above, as one pull request.

## Done when

- Every superpowers skill in the table has an entry, and every dropped idea is marked restore or leave out, with its reason.
- The document names the superpowers commit it was read at.
