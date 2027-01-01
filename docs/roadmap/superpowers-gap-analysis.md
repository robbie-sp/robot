# Superpowers gap analysis

## Outcome

A clear account of what Development's Skills dropped when they were trimmed from superpowers, and a recommendation for each gap: restore it, or leave it out with a reason. The trimming was heavy, and the owner's view is that some of it went too far.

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
- Write the result as one document, by Skill, in the form of the Skill improvements. Where an idea is already among the Skill improvements recommendations, say so rather than repeat it.

**Out:**
- `writing-skills`: [Skill testing](../../apps/development/skills/skill-writing/testing.md) restores it.
- Making the changes. The recommendations become a later project, tested as Skill testing says.

## Findings

### What was read, and how to reproduce it

Each superpowers skill in the table, with every supporting file, was read at commit `22f0b463e7a5e579904dd6211a520321035526f7` (release v7.0.2) and set beside the Development Skill as it stands at `eefe859` on `main`. To reproduce: `git clone https://github.com/obra/superpowers`, `git checkout 22f0b463e7a5e579904dd6211a520321035526f7`, and read `skills/<name>/`. The `SKILL.md` sizes above match that commit byte for byte.

The verdicts are a reading of each idea, not a test. No baseline run shows that a dropped idea would have changed an agent's behaviour. Every **restore** is therefore subject to the baseline in [Skill testing](../../apps/development/skills/skill-writing/testing.md), and one whose baseline shows no failure is dropped.

### How to read the verdicts

| Verdict | Meaning |
|---|---|
| **Restore** | Bring the idea back, in the wording of the Change list. The priority is in brackets. |
| **Leave out** | With one reason: **needs a person** (Steps run unattended); **owned elsewhere** (Core or a named Skill); **restates a standard** (a named one); **bulletproofing** (a rule table or red-flag list that [Skill testing](../../apps/development/skills/skill-writing/testing.md) allows only where a baseline shows a rule broken); or **reversed on purpose**. |
| **In Skill improvements** | Already recommended in the Skill improvements, at the section named. Not repeated. |
| **Kept** | Not dropped. Listed only where it prevents a false gap. |

### Summary

| Pair | Dropped | Restore | Leave out | Priority of the restores |
|---|---|---|---|---|
| brainstorming → `design-writing`, `project-design` | 19 | 3 | 16 | High: builder check |
| writing-plans → `plan-writing` | 11 | 4 | 7 | High: Review Focus; medium: step content |
| test-driven-development → `test-first` | 9 | 4 | 5 | Medium: mocks, behaviour not text |
| systematic-debugging → `debugging` | 12 | 5 | 7 | Medium: no root cause found |
| receiving-code-review → `receiving-review` | 12 | 2 | 10 | Low-medium |
| verification-before-completion → `verification` | 6 | 2 | 4 | Medium |
| requesting-code-review → `giving-review` | 10 | 3 | 7 | Medium: "vision document" |

Ideas marked Kept or in Skill improvements are not counted. Two restores come from the same root: the builder check and Review Focus both ask what a design or plan leaves unsaid, and are best written together.

### `brainstorming` → `design-writing`, `project-design`

**Today.** `design-writing` and `project-design` together keep what a design covers, Ground first, options, Proportion, and recording only real choices (4.6 KB). Superpowers' 15.2 KB skill is mostly a conversation with a person; the supporting files are `builder-check-prompt.md`, `visual-companion.md` and its `scripts/`.

| Dropped idea | Source | Verdict | Reason |
|---|---|---|---|
| Triage "what do I know": a complete request is done, not discussed | SKILL.md | Leave out | Owned by the Manager, which chooses the Step. |
| Echo the request, ask the one open question about *why*, one question at a time, no menus | SKILL.md | Leave out | Needs a person. `design-writing` step 1 already says decide, state the assumption, flag. |
| Offer to "just dive in"; opt out of questions | SKILL.md | Leave out | Needs a person. |
| Play back each part in 200–300 words and ask what is wrong | SKILL.md | Leave out | Needs a person. |
| Plain language, match their vocabulary | SKILL.md | Leave out | Needs a person; written text is `document-standards`. |
| "Only what they said is theirs; fill-ins are proposals" | SKILL.md | Leave out | Owned by the Steer, which marks each judgement call owner or technical. |
| Anti-goals: what would make it a failure although it works | SKILL.md | **Restore** (medium) | A Task design has Outcomes and out of scope only; `project-design` already names anti-goals. |
| Prior art the owner has seen, loved or hated | SKILL.md | Leave out | Needs a person. |
| Approaches in a message of their own; the human picks | SKILL.md | Leave out | Needs a person; Core's design gate is the pick. |
| Drop weak alternatives, sketch the survivors with trade-offs, say "one sensible way" and why | SKILL.md | **Restore** (low) | `design-writing` step 2 names alternatives but not sketching them. |
| Recon on the web and the owner's data | SKILL.md | Leave out | Owned by Ground first (the repository) and the [`spike`](../../apps/development/skills/spike/SKILL.md) Skill (the rest). |
| Spike to feel things out | SKILL.md | Leave out | Owned by the [`spike`](../../apps/development/skills/spike/SKILL.md) Skill. |
| Visual companion: a browser server and helper scripts | `visual-companion.md`, `scripts/` | Leave out | Needs a person watching a browser. `visual-design` owns visuals. |
| Size the work: short or full design; split independent projects | SKILL.md | Leave out | Owned by `design-writing` Proportion, `judgement`, and Task sizing in Skill improvements (`project-design-plan`). |
| The design lists "what is left to the builder" | SKILL.md | Leave out | Owned by `judgement` (decide within scope). |
| **Builder check**: a fresh subagent reads the design as the planner and lists, ranked, the questions it would still need answered; sort into answered, minor, and the owner's; one round | `builder-check-prompt.md` | **Restore** (high) | `giving-review` Design mode (Skill improvements) checks Outcomes against Design, not whether a planner can proceed without guessing. |
| Hard gate: nothing built before the design is approved | SKILL.md | Leave out | Owned by Core's gates; the Step writes no repository file. |
| Hand off to `writing-plans` only; save under `docs/superpowers/specs` | SKILL.md | Leave out | Owned by Core and the working documents. |
| Red flags table | SKILL.md | Leave out | Bulletproofing. |

**Change.**
- `design-writing` step 1 gains anti-goals: "what would make this a failure although it works".
- `design-writing` step 2: sketch each surviving option concretely with its trade-off; where one way fits, say so and why the others do not.
- **Builder check**, unattended: before reporting, a subagent reads the design as the planner and lists the questions it would still need answered, ranked. Answer them in the design, settle the minor ones as a marked own call, and put the owner's into the Steer as open questions. One round. Subagents inside a Step are allowed. This is adjacent to, not the same as, the independent design-review Step that Skill improvements raises as a flag.

### `writing-plans` → `plan-writing`

**Today.** The Task template, ordered small steps each with its test, Interfaces consumes and produces, file map, outcome coverage (1.5 KB in superpowers terms; 3.4 KB now, after the template change recommended in Skill improvements). Superpowers' skill has no supporting files.

| Dropped idea | Source | Verdict | Reason |
|---|---|---|---|
| Announce at start; execution handoff; "for agentic workers" header with checkboxes; save location | SKILL.md | Leave out | Owned by Core, which runs and tracks Steps. |
| Scope check: split a plan per subsystem | SKILL.md | Leave out | Owned by Task sizing in Skill improvements (`project-design-plan`). |
| File structure rationale: files that change together live together | SKILL.md | Leave out | Owned by `architecture`, and its check 9 in Skill improvements. |
| Right-size a step: fold setup, configuration and docs into the step that needs them; split only where a reviewer could reject one and approve the next | SKILL.md | **Restore** (low) | `plan-writing` says a step is "small enough to finish and check alone" but not what to fold in. |
| Step granularity: write test, run, implement, run, commit as separate steps | SKILL.md | Leave out | Restates `test-first`; commits belong to `pull-request`. |
| Plan header: Goal, Architecture, Tech Stack, Spec link | SKILL.md | Leave out | Owned by the Task template; the Project design is a working document. |
| Global constraints copied verbatim into the plan | SKILL.md | Leave out | The execute Step reads the Project design; copying breaks the no-duplication rule. A step still names the exact values the design pins. |
| **A step is done when the implementer can write exactly one reasonable thing**: a test step carries the test's name and assertions with literal values; a code step the signature, file and pinned values; a verification step the command and the output that means pass | SKILL.md | **Restore** (medium) | Not in `plan-writing` (it says only "no full code") and not in Skill improvements, which adds consumes and produces. |
| **Review Focus**: the five inputs or failure modes the design implies but no test exercises that most likely hurt a user, most likely first, each given a test in the owning step | SKILL.md | **Restore** (high) | `plan-writing` checks Outcomes against steps one way; nothing asks what the Outcomes miss. |
| Proportion: a plan several times longer than its design, or mostly code blocks, is a transcript | SKILL.md | **Restore** (low) | `design-writing` has Proportion; `plan-writing` has none. Skill improvements says only that a step does not carry full code. |
| Interfaces, file map, no placeholders, consistent names, outcome coverage | SKILL.md | Kept | Already in `plan-writing`; Skill improvements describes the same. |
| DRY, YAGNI, frequent commits | SKILL.md | Leave out | Restates `code-standards` item 3 and `pull-request`. |

**Change.**
- A step is done when the implementer can write exactly one reasonable thing: name the test and its assertions with the design's literal values, the code step's signature, file and pinned values, and the verification step's command and passing output.
- **Review Focus**, in the Execution plan beside the Verification list: up to five inputs or failure modes the design implies but no test exercises, most likely first, each with a test added to the owning step. An empty section means it was checked.
- A step folds in the setup and docs it needs, and is split only where a reviewer could reject one step and approve the next.
- Proportion: a plan far longer than its design, or mostly code, is a transcript; cut it.

### `test-driven-development` → `test-first`

**Today.** The cycle (failing test, see it fail, least code, tidy) and seven lens checks (3.8 KB). Superpowers' supporting file is `writing-good-tests.md`.

| Dropped idea | Source | Verdict | Reason |
|---|---|---|---|
| Iron law, delete code written first, bug fix needs a test, red then green, whole-suite run | SKILL.md | Kept | In `test-first` and `verification`. |
| When to use, with exceptions (prototypes, generated code, configuration) decided by "your partner" | SKILL.md | Leave out | Needs a person; throwaway work is the [`spike`](../../apps/development/skills/spike/SKILL.md) Skill. |
| Output pristine: no errors or warnings after green | SKILL.md | Leave out | Owned by `verification`, which reads the whole output. |
| Good and bad worked examples, bug-fix example, checklist | SKILL.md | Leave out | Restates the cycle. |
| Rationalizations table, red flags, "letter is spirit" | SKILL.md | Leave out | Bulletproofing. |
| When-stuck table | SKILL.md | Leave out | "Must mock everything" is `design-writing`'s coupling check; "ask your partner" needs a person. |
| Name the break before the test body; independent expected values; no change detectors; mutation check | `writing-good-tests.md` | In Skill improvements | `test-first`. |
| **No mocks unless unavoidable**: mock at the slow or external level after learning the real side effects; doubles specific about arguments and branches; mocks mirror the real structure; prefer real components when setup outgrows the test | `writing-good-tests.md` | **Restore** (medium) | Skill improvements has only "assert on a mock"; lens check 5 catches only a patch of a name that does not exist. |
| **Production classes carry production methods only**: a method called only from tests belongs in test utilities | `writing-good-tests.md` | **Restore** (low) | Visible in a diff, so a lens check; not in Skill improvements. |
| **Behaviour, not text**: a test that greps a script, Skill or config for a line proves only that the source is the source; run scripts on controlled inputs; prose for humans earns no test | `writing-good-tests.md` | **Restore** (medium) | Not in Skill improvements. Check against `test_skill_layout.py` first: a layout test checks structure, not wording. Skill testing restores the consuming-agent test. |
| Test your boundary, not the framework; trivial constructors, getters and constants earn tests only when they validate, derive or cause effects | `writing-good-tests.md` | **Restore** (low) | Not in Skill improvements; one lens line. |

**Change.**
- Cycle, **Do not**: mock what the test could run for real; mock only at the slow or external level after learning the real side effects, with a double as specific as the real call and as complete as the real structure.
- Cycle, **Do not**: test text. A test of a script runs it on controlled input; prose for humans earns none.
- Lens, two checks: a method in production code called only from tests; a test of the framework or of a trivial getter, constructor or constant.

### `systematic-debugging` → `debugging`

**Today.** Find the cause before fixing, compare with a working case, one hypothesis at a time, and stop after three failed fixes (1.5 KB). Superpowers' supporting files are `root-cause-tracing.md`, `defense-in-depth.md`, `condition-based-waiting.md` with `condition-based-waiting-example.ts`, and `find-polluter.sh`.

| Dropped idea | Source | Verdict | Reason |
|---|---|---|---|
| Iron law; "especially under time pressure"; when not to skip | SKILL.md | Leave out | Bulletproofing: a pressure scenario for Skill testing. |
| **Check what changed**: diff, recent commits, new dependencies, configuration, environment | SKILL.md | **Restore** (low) | `debugging` mentions an earlier commit only as a comparison. |
| Pattern analysis: read the reference completely, understand dependencies | SKILL.md | Leave out | Owned by step 3 (compare with a working case) and `design-writing` Ground first. |
| "When you do not know, say so and ask for help" | SKILL.md | Leave out | Needs a person; `judgement` says flag or stop. |
| One fix, no "while I am here" refactoring | SKILL.md | Leave out | Owned by the intent lens ("nothing unrelated slipped in"). |
| Three failed fixes mean architecture; each fix reveals new coupling elsewhere | SKILL.md | Leave out | `debugging` keeps the rule in a sentence; the list adds no decision. |
| Red flags, rationalizations, "your partner's signals" | SKILL.md | Leave out | Bulletproofing; the signals need a person. |
| **When no root cause is found** (environmental, timing, external): record what was investigated, handle it (retry, timeout, clear error), add logging | SKILL.md | **Restore** (medium) | `debugging` has no ending for a failure that cannot be reproduced; an unattended Step needs one. |
| Instrument when reading cannot trace: log stack and context before the operation, to stderr | `root-cause-tracing.md` | **Restore** (low) | One sentence, with "remove it before commit", as ruff T201 reports prints. |
| Bisect test files to find the one that leaves state behind | `find-polluter.sh` | **Restore** the recipe (low); leave out the script | The script runs `npm test`; the recipe, one line, applies to pytest. |
| Validate at every layer after the fix | `defense-in-depth.md` | Leave out | Contradicts `code-standards` item 5 (validate where input enters, trust after) and its defensive-bloat check. |
| Wait for the condition, not a guessed delay; a delay only with its reason | `condition-based-waiting.md`, `condition-based-waiting-example.ts` | **Restore** (low-medium) | `correctness` check 3 covers sleeps in code, not in tests. One paragraph; the TypeScript example stays out. |

**Change.**
- Step 1 also reads what changed: the diff, recent commits, dependencies, configuration, environment.
- **No root cause found.** For an environmental, timing or external failure, write down what was investigated, handle the failure (retry, timeout, a clear error), add logging, and report it as a flag.
- When reading cannot trace a bad value, log the stack and context before the operation, to stderr, and remove it before commit.
- A test that pollutes state is found by bisecting the test files.
- A test waits for a condition, not a guessed delay; a delay carries its reason.

### `receiving-code-review` → `receiving-review`

**Today.** Steps 2–8: verify each item, fix in order, answer with a disposition and evidence, no praise (2.7 KB). Superpowers' skill has no supporting files.

**Reversed on purpose.** "Unclear feedback: stop and ask before any item" needs a person; step 2 takes the likeliest reading and flags it. "The owner is trusted and implemented as given" is reversed: step 6 checks an owner's request too. "Test each fix individually" is reversed: one check per set, because the check costs about 85 s (`verification`).

| Dropped idea | Source | Verdict | Reason |
|---|---|---|---|
| Response pattern, forbidden praise, order of work, "no thanks" | SKILL.md | Kept | In `receiving-review` steps 2–8. |
| Unclear feedback: stop and ask | SKILL.md | Leave out | Reversed on purpose (above). |
| The owner is trusted | SKILL.md | Leave out | Reversed on purpose (above). |
| **External reviewer checks**: correct here, **breaks existing behaviour, the reason the code is as it is (log, blame)**, reviewer has the full context | SKILL.md | **Restore** (low-medium) | Step 3 checks only the claim, by `rg`. Works on all platforms: leave out, there is one platform. |
| Cannot verify: say so and ask | SKILL.md | Leave out | Owned by `judgement`. |
| Conflict with the owner's earlier decision: stop and discuss | SKILL.md | Leave out | Owned by steps 5 and 6. |
| **YAGNI check**: "do it properly" for code nothing calls is answered by proposing removal | SKILL.md | **Restore** (low) | `code-standards` flags speculative generality in a diff, but nothing tells the author to answer a finding that way. |
| When and how to push back | SKILL.md | Leave out | Restates the dispositions `rejected` and `flagged`. |
| Uncomfortable pushing back aloud | SKILL.md | Leave out | Needs a person. |
| Gracefully correcting your pushback | SKILL.md | Leave out | Restates step 8 (state the fix, no agreement). |
| Test each fix individually | SKILL.md | Leave out | Reversed on purpose (above). |
| Mistakes table, real examples | SKILL.md | Leave out | Bulletproofing. |
| Reply in the review thread | SKILL.md | Leave out | Owned by `pull-request` step 6. |

**Change.**
- Step 3, for an external reviewer's claim: also check that it would not break existing behaviour, and why the code is as it is (`git log`, `git blame`).
- A finding that asks for more thorough handling of code nothing calls is answered by proposing its removal.

### `verification-before-completion` → `verification`

**Today.** The five-step gate and "a claim names the command and result" (1.7 KB).

| Dropped idea | Source | Verdict | Reason |
|---|---|---|---|
| Iron law, five-step gate, a claim names the command and result | SKILL.md | Kept | In `verification`. |
| Build is not the linter | SKILL.md | Leave out | Restates the one script, `platform/check`. |
| Regression test: revert the fix and see it fail | SKILL.md | Leave out | Owned by `test-first` (red before green), and the mutation check in Skill improvements. |
| **A delegated agent's "success" is checked against the diff or output before it is repeated** | SKILL.md | **Restore** (medium) | Lens subagents exist (`giving-review` step 5), but only candidates are refuted; a subagent's claim of a run or a fix is not. |
| **Requirements met**: walk the plan's Verification list one Outcome at a time; passing tests is not "complete" | SKILL.md | **Restore** (medium) | `plan-writing` writes the list; no Skill makes `execute` walk it before reporting. |
| Red flags (hedge words, satisfaction), rationalizations, "the rule applies to paraphrases" | SKILL.md | Leave out | Bulletproofing. |
| When to apply: before commit, push, next task, delegating | SKILL.md | Leave out | Owned by `execute` step 5. |

**Change.**
- A subagent's report of a run, a fix or a pass is checked against the diff or the output before it is repeated.
- Before reporting, walk the plan's Verification list one Outcome at a time and say how each was shown. Passing tests alone is not "complete".

### `requesting-code-review` → `giving-review`

**Today.** `giving-review` grew (3.0 KB → 6.2 KB → 8.0 KB now), so the gap is what the supporting file `code-reviewer.md` held.

| Dropped idea | Source | Verdict | Reason |
|---|---|---|---|
| When to request: after each task, before merge, when stuck, before refactoring | SKILL.md | Leave out | Owned by the Manager, which schedules validate; "when stuck" is `judgement`. |
| Base and head SHAs, placeholders, "context never the session history" | SKILL.md | Leave out | Owned by Core, which builds the context. |
| Act on feedback by severity; push back when wrong | SKILL.md | Leave out | Owned by `receiving-review`. |
| Strengths first; Critical, Important, Minor; "ready to merge: yes, no, with fixes" | `code-reviewer.md` | Leave out | Reversed on purpose: finding, deferred, flag, dropped and `pass` or `fail`; praise is noise (`giving-review` evidence rule). |
| What to check: plan, quality, architecture, tests, production readiness | `code-reviewer.md` | Leave out | Restates the lenses; risk is in step 9. |
| **"The spec is a vision document"**: for behaviour the plan is silent on, judge by what a reasonable user expects, graded by effect | `code-reviewer.md` | **Restore** (medium) | The intent lens asks only that the plan was followed. Pairs with Review Focus. |
| **"Declined to judge"**: each behaviour set aside as outside the plan, one line and a reason, so nothing is dropped silently | `code-reviewer.md` | **Restore** (low) | `not_checked` lists skipped lenses only. |
| **The reviewer does not spawn subagents** | `code-reviewer.md` | **Restore** (low) | Lens subagents are allowed, but nothing stops recursion; one line in the lens prompt. |
| Read-only: inspect another revision in a separate worktree | `code-reviewer.md` | Leave out | A Step may not leave its worktree; `git show` and `git diff` suffice. |
| Inline review burns context; never skip review because it is simple | SKILL.md | Leave out | Bulletproofing; Core validates every Task. |

**Change.**
- Intent lens: for behaviour the plan is silent on, judge by what a reasonable user would expect and grade by effect.
- Report each behaviour set aside as outside the plan, one line and a reason, beside `not_checked`.
- Lens prompt: "do not spawn subagents".

### Not recommended

- **Bulletproofing tables** (red flags, rationalizations, mistakes), in all seven. They restate rules; [Skill testing](../../apps/development/skills/skill-writing/testing.md) adds one back only where a baseline shows the rule broken.
- **Chat choreography** (one question at a time, play back, "just dive in", pushing back aloud). It needs a person; Steps run unattended and Core's gates are the person.
- **Execution handoff, save locations, announcements.** Core runs, tracks and stores.
- **`defense-in-depth.md`.** It contradicts `code-standards` item 5.
- **Visual companion.** It needs a person at a browser.

**Restores, by value.** High: builder check, Review Focus. Medium: step content, mocks, behaviour not text, no root cause found, delegated-agent claims, walking the Verification list, "vision document", anti-goals. The rest are low.

## Proposed Tasks

1. **Gap analysis.** This document, as one pull request.
2. **Restore the gaps.** Make the **restore** changes above, Skill by Skill, by value: the builder check and Review Focus first, then the medium ones, then the low. Test each as [Skill testing](../../apps/development/skills/skill-writing/testing.md) says, and drop any restore whose baseline shows no failure.

## Done when

- Every superpowers skill in the table has an entry, and every dropped idea is marked restore or leave out, with its reason.
- The document names the superpowers commit it was read at.
