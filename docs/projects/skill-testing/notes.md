# Skill testing: notes

> **Layer.** Input to the Project design (Development specification §3) for the [Skill testing](../../roadmap/skill-testing.md) roadmap brief. The Project has one Task. The Project design Step reads these notes and checks them against the repository. The decisions in §2 are the owner's.
>
> **Source.** Superpowers' `writing-skills` skill (`github.com/obra/superpowers`, MIT, `skills/writing-skills/`, last changed in commit `2ce8aa1`, 2026-10-21) and its `references/`. It was read on 2026-12-05, together with this repository's `skill-writing` on the same date.

## 1. Why

When superpowers was copied in (Development implementation decisions §2), `writing-skills` became `skill-writing`. The copy kept its idea, that a Skill is tested, and dropped its method: 16.7 KB plus a 12.6 KB testing reference became 1.8 KB. What is left is one paragraph, "Test it": a trial with a fresh `pi -a -p` session, and a failing case first when a Skill misbehaves. In practice Skill edits land untested. The owner's view is that the method should not have been cut.

The [Skill improvements](../../roadmap/skill-improvements.md) Project depends on this one. Each of its candidate changes is kept only if a baseline run shows the failure it addresses. That needs a written method for running the baseline.

| | `skill-writing` today | After |
|---|---|---|
| When a Skill is tested | When it misbehaves, or as a trial | Every new Skill and every edit, before it lands |
| Before changing a Skill | Nothing required | A baseline run *without* the change, its failures quoted exactly |
| Evidence the change works | A trial, by judgement | The same scenarios *with* the change, compared with a no-guidance control |
| How the wording is chosen | "Keep it short; drop persuasion" | The form matched to the failure the baseline showed (§3.3) |
| Bulletproofing (excuse tables, red flags) | Dropped | Added only where a baseline shows a rule broken under pressure |
| Where scenarios live | Nowhere | `apps/development/evals/<case>/case.yaml`, so they can be rerun |
| What runs the scenarios | Unstated | Nested `pi -p` with explicit Skill paths, proven first (§4) |

## 2. Decisions taken

- **Superpowers' testing method comes back** into `skill-writing`. It applies to every new Skill and every edit.
- **Bulletproofing is evidence-led.** Excuse tables, red flags and prohibitions are added only where a baseline shows an agent breaking a rule under pressure. That is superpowers' own "match the form to the failure" rule, and it keeps `skill-writing`'s preference for short Skills wherever no test calls for more.
- **Only `skill-writing` is restored here.** Re-auditing the other Skills trimmed from superpowers (`plan-writing` 10.3 → 1.5 KB, `debugging` 9.5 → 1.5 KB, `test-first` 9.6 → 3.8 KB, and others) is later work. It is driven by what the baseline runs in Skill improvements show, not done blind.
- **A proof comes first.** Nested `pi -p` from a Session is shown to work (auth, isolation, cost) before the method relies on it, in the way the agentic review proved pi-subagents.
- **Scenarios become eval cases**, and each pull request that changes a Skill reports the baseline and the with-change results.

## 3. What to restore

### 3.1 The cycle

From `writing-skills` → "RED-GREEN-REFACTOR for Skills" and `references/testing-skills-with-subagents.md`:

```mermaid
flowchart LR
  R["RED: run scenarios without the change;<br/>quote each failure and excuse exactly"] --> Q{Did the control fail?}
  Q -->|no| S["Stop: nothing to fix,<br/>write no guidance"]
  Q -->|yes| G["GREEN: smallest wording that<br/>addresses those failures"]
  G --> V["Run the same scenarios with the change"]
  V -->|new loophole| F["REFACTOR: close it, rerun"]
  F --> V
  V -->|complies| D[Done]
```

- **The rule.** "No skill without a failing test first", for edits as much as for new Skills. A change written before its baseline is set aside and redone from the baseline.
- **The stop.** "If the control doesn't exhibit the failure, there is nothing to fix — stop, don't author the guidance." This filters out the guidance nobody needed.

### 3.2 Micro-tests before full scenarios

From `writing-skills` → "Micro-Test Wording Before Full Scenarios":

1. One fresh-context sample per run. The system context is the realistic one, the whole Skill and not the new wording alone. The task tempts the failure.
2. Always a no-guidance control.
3. Five or more runs per variant: one sample proves nothing.
4. Read every flagged match yourself; counting alone overstates both failure and success.
5. Variance is a measure: wording that lands gives the same shape every time.

Micro-tests check wording. A discipline Skill also gets a full scenario.

### 3.3 Match the form to the failure

From `writing-skills` → "Match the Form to the Failure". This is the part that most changes how Skills here are written:

| What the baseline shows | Right form | Wrong form |
|---|---|---|
| A rule known and broken under pressure | A prohibition, plus an excuse table and red flags | Soft guidance ("prefer…") |
| Output with the wrong shape | A recipe: what the output *is*, its parts in order | A list of don'ts |
| A required element left out | A required slot in the template | A reminder near the template |
| Behaviour that depends on a condition | A conditional on something observable | A rule plus exemptions |

Also: no nuance clauses ("don't X unless it matters"), and exemption clauses do not scope.

### 3.4 Testing by kind of Skill

From `writing-skills` → "Testing All Skill Types", mapped to Robot's kinds:

| Superpowers kind | Robot Skills | Test with |
|---|---|---|
| Discipline (rules) | `test-first`, `verification`, `debugging`, `judgement`, `receiving-review` | Pressure scenarios, several pressures combined |
| Technique (how-to) | `design-writing`, `plan-writing`, `pull-request`, Step Skills | Application, variation, missing information |
| Pattern (mental model) | the lens Skills (`architecture`, `correctness`, `security`, `code-standards`, `document-standards`) | Recognition, application, counter-examples (bait) |
| Reference | none today | Retrieval, application |

The existing lens cases (`validate-false-positive-bait` and others) are already pattern tests. The method generalises them.

### 3.5 Pressures for unattended Steps

Superpowers' pressures are human ones: time, sunk cost, authority, exhaustion. A Session feels different ones. Scenarios here use those:
- the last allowed round (`validate_max_rounds`);
- a red check the Session did not cause;
- the owner's feedback contradicting the plan;
- a large diff, or a long context already used;
- an outcome contract that is easier to satisfy by skipping the step.

## 4. Adapting it to Robot

**Which runner.** Superpowers runs scenarios with subagents. pi-subagents children here load their Skills from the Development package, not the worktree: that was the agentic review's fix for "a branch under review can supply its own reviewer's lenses" (`docs/projects/agentic-review/design.md` §9). A child would therefore test the deployed Skill, not the edit. A nested `pi -p` started by the Session can name the edited Skill directly. The flags below are those of the agentic review's proof:

```sh
pi -p --no-skills --no-extensions --no-prompt-templates --no-themes --no-context-files \
  --skill <worktree>/apps/development/skills/<name> "<scenario>"
```

The control is the same command with the Skill at the base branch's version, or with no Skill at all.

**What the proof must show**, recorded in the Task's design section as the agentic review recorded its proofs:
- a nested `pi -p` started from inside a Development Session authenticates, with no prompt;
- the child sees only the named Skill, and no `AGENTS.md` or user-level Skill;
- the child's cost reaches the parent's Session stats, or is measured separately;
- five runs of one micro-test finish in a time and cost that make about 150 runs per Project affordable.

If the proof fails, the fallback is the owner running the scenarios in an attended session and putting the results in the pull request. The method stays the same.

**Where things go.**
- `skill-writing/SKILL.md`: the cycle, the stop, the form table, and what a pull request reports. It stays about a screen long.
- Supporting files beside it (`README.md` → Skills allows them): the testing method (micro-tests, pressure scenarios, the Robot pressures), and bulletproofing, loaded only when a baseline calls for it. These are adapted from superpowers, not copied whole.
- Scenarios: `apps/development/evals/<case>/case.yaml`, following today's case shape (`name`, `covers`, `origin`, `notes`, a plant or scenario, `expect`). Generalise `test_lens_eval_cases.py` to discover cases, so a non-review case is checked for form. The Knowledge project's runner reruns them later.
- The pull request description: for each Skill changed, the scenario, the baseline result (quoted), the with-change result, and the number of runs.

**Not restored:** superpowers' install paths and runtime notes; `anthropic-best-practices.md` (46 KB; link to it rather than copy it); `persuasion-principles.md` (bulletproofing names the techniques it needs); graphviz conventions (Robot uses Mermaid); the "required background" link to superpowers' TDD skill (`test-first` holds the cycle here).

## 5. Testing the restored Skill

The restored `skill-writing` is itself tested by its own method.
- **Baseline.** A fresh session is asked to make a small edit to a Skill, without being told to test it. With today's `skill-writing` the expected failure is an edit with no baseline run.
- **With the change.** The same request leads to a baseline run before the edit, unprompted, and to results in the description.

## 6. Context documents to update

- Development implementation decisions §2: the `writing-skills` row says it was restored with its testing method.
- `skill-writing`'s own list of Step Skills, which omits `task-design` and `project-design`.

## 7. Open questions

- **Cost.** Five runs per variant, a control and a pressure scenario per discipline Skill: the proof's cost figure decides whether every edit gets full scenarios or micro-tests only.
- **Nested pi under Core's containers.** Core completion Task 5 moves Sessions into containers. The proof is on the host; the container profile must keep nested `pi -p` possible, or the attended fallback becomes the rule.
- **Nondeterminism.** Five runs show a tendency, not a guarantee. A scenario that passes four times in five is reported as that, not as passing.
