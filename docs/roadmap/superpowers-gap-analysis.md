# Superpowers gap analysis

## Outcome

Development's Skills have back what is worth restoring from the [superpowers](https://github.com/obra/superpowers) skills they were trimmed from, read at commit `22f0b463e7a5e579904dd6211a520321035526f7` (release v7.0.2).

A verdict is a reading of the idea, not a test. Every restore is tested as [Skill testing](../../apps/development/skills/skill-writing/testing.md) says.

## To restore

### `receiving-code-review` → `receiving-review`

| Dropped idea | Source | Verdict | Reason |
|---|---|---|---|
| **External reviewer checks**: correct here, **breaks existing behaviour, the reason the code is as it is (log, blame)**, reviewer has the full context | SKILL.md | **Restore** (low-medium) | Step 3 checks only the claim, by `rg`. Works on all platforms: leave out, there is one platform. |
| **YAGNI check**: "do it properly" for code nothing calls is answered by proposing removal | SKILL.md | **Restore** (low) | `code-standards` flags speculative generality in a diff, but nothing tells the author to answer a finding that way. |

**Change.**
- Step 3, for an external reviewer's claim: also check that it would not break existing behaviour, and why the code is as it is (`git log`, `git blame`).
- A finding that asks for more thorough handling of code nothing calls is answered by proposing its removal.

### `requesting-code-review` → `giving-review`

| Dropped idea | Source | Verdict | Reason |
|---|---|---|---|
| **"The spec is a vision document"**: for behaviour the plan is silent on, judge by what a reasonable user expects, graded by effect | `code-reviewer.md` | **Restore** (medium) | The intent lens asks only that the plan was followed. Pairs with Review Focus. |
| **"Declined to judge"**: each behaviour set aside as outside the plan, one line and a reason, so nothing is dropped silently | `code-reviewer.md` | **Restore** (low) | `not_checked` lists skipped lenses only. |

**Change.**
- Intent lens: for behaviour the plan is silent on, judge by what a reasonable user would expect and grade by effect.
- Report each behaviour set aside as outside the plan, one line and a reason, beside `not_checked`.

### Not recommended

- **Bulletproofing tables** (red flags, rationalizations, mistakes), in all seven. They restate rules; [`skill-writing`](../../apps/development/skills/skill-writing/SKILL.md) adds one back only where a run shows a rule broken under pressure.
- **Chat choreography** (one question at a time, play back, "just dive in", pushing back aloud). It needs a person; Steps run unattended and Core's gates are the person.
- **Execution handoff, save locations, announcements.** Core runs, tracks and stores.
- **`defense-in-depth.md`.** It contradicts `code-standards` item 5.
- **Visual companion.** It needs a person at a browser.

## Done when

- Each change above is in its Skill, or dropped because its test did not show it working as intended.
