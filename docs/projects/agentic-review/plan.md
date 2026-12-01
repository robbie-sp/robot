# Agentic review: implementation plan

> **How this Project is built.** This Project is built outside Development, in Claude Code sessions, as a stack of pull requests that the owner reviews and merges in order before any further work on the Development app. So this file replaces the Project plan and Task plan Steps the app would run. Each pull request below is one Task with its plan. Design decisions are in [`design.md`](design.md) and are not reopened here. A pull request that departs from the design says so in its description and updates the design's "As built" notes.

## 1. The stack

```mermaid
flowchart TD
  P0["0 · Docs: research, design, plan, roadmap"] --> P1
  P1["1 · Check tooling: import-linter, deep checks 🔒"] --> P2
  P2["2 · Session profile and pi-subagents 🔒"] --> P3
  P3["3 · Review data: findings, answers, flags, ledger"] --> P4
  P4["4 · Review Skills and lenses"] --> P5
  P5["5 · The owner's view: draft PRs, Steer Notes, merge Note 🔒"] --> P6
  P6["6 · Project review closing Task"] --> EV
  EV(["Evaluation: deep review of the whole result,<br/>in an attended pi session"])
```

🔒 means the pull request touches `platform/` and merges through `merge_platform_pr`.

| # | Pull request | What changes for the owner | Commits inside, for review |
|---|---|---|---|
| 0 | Docs | Nothing yet; the whole is agreed | — |
| 1 | Check tooling | The check enforces import boundaries; `platform/check deep` exists | import-linter · deep checks |
| 2 | Session profile and pi-subagents | Nothing until used; proves lenses can run | Core profile · pin and agents · proof |
| 3 | Review data | Outcomes carry evidence; rounds remember | shapes · answers · ledger |
| 4 | Review Skills and lenses | Validate reviews through lens subagents and refutes | prompt-to-Skill move · lens Skills · procedure · wiring and proof |
| 5 | The owner's view | Draft until pass; Steer Notes; the review in the merge Note | `pr_ready` · Steer Notes · merge Note |
| 6 | Project review closing Task | Each Project ends with a deep review and a refactor | manifest and migration · review Step · Manager |

**Why this order:**
- **Tooling first.** It is independent, and every later PR is checked by it.
- **The riskiest assumption second:** that pi-subagents runs under the Session profile. If PR 2's proof fails, the stack stops for the design's fallback (lens passes in the coordinator's own context), which changes only PR 4's wiring.
- **The data shapes (3) before the Skills (4) that describe them,** so the procedure can name exactly what to produce. PR 4 is the one PR that changes what validate does.
- **What the owner sees (5) and the Project tier (6) last.**

**Inside each PR,** a mechanical commit (a move, a rename, deleted prose) is never mixed with a behaviour commit, and the description lists the commits in reading order. Seven PRs, each read commit by commit, is easier than seventeen with rebases between them.

**When to deploy.** Hold the deploy until PR 6 has merged, and start no Development Project in between. That way no running Task sees its outcome shapes change (PR 3) or its closing Task renamed (PR 6). Every PR still leaves `platform/check` passing.

## 2. Conventions for every pull request in the stack

**Branches and bases:**
- Branches are named `review/N-<slug>`, and each PR's base is the previous branch. PR 0's base is `main`.
- After a merge, the next branch is rebased onto `main` as the `pull-request` Skill (step 7) says.

**Descriptions** follow `code-standards` "Changes":
1. what changes for the owner, before and after;
2. **Review guide:** the commits in reading order, which are mechanical, which carry the decision, and what to try;
3. the design section it implements, and any departure;
4. the check run, with its result.

**Tests first**, as `test-first` says.

**From PR 4 on**, the description includes a light review of the PR's own diff, run in an attended pi session (§4 says how), with the findings answered. The owner's review stays the gate.

**Proofs that need pi.** PRs 2 and 4 include a real run on rob-mini. The run's command and output go in the description, and a summary goes in the design's "As built".

## 3. The pull requests

### PR 0 · Docs

1. `docs/research/agentic-code-review.md`, `design.md` and this plan, as on the branch.
2. `docs/roadmap/README.md`: add *Agentic review* before the Development app project.
3. `docs/roadmap/development-app.md`, each change marked "delivered by Agentic review":
   - Task 1 keeps only `stop`;
   - Task 3 keeps the closing Task as `project_review` and drops only its design-file removal;
   - Task 8 takes design §5.9;
   - Task 11 covers only the planning Steps.
4. `context/development/implementation-decisions.md` §2: narrow the subagent line as design §6 says.

**Review guide:** design §2 (today versus after), §5.1 (tiers), §6 (options).

### PR 1 · Check tooling 🔒

**Commit 1, import boundaries:**
1. Add `import-linter` to the dev dependencies.
2. Contracts in `pyproject.toml`:
   - `core` must not import `development` or `noticeboard`;
   - the apps must not import each other.

   No contracts inside Core yet; the description lists the layers found, for later.
3. `check_lint` runs `lint-imports`.
4. Delete `test_core_does_not_import_development`, which the contract replaces.

**Commit 2, deep checks:**
1. Add `vulture`, `pylint` (used only for `duplicate-code`) and `mutmut` to the dev dependencies.
2. `platform/check deep <paths...>`, not part of `all`. It runs vulture with `platform/vulture_whitelist.py`, pylint `duplicate-code`, and `mutmut` time-boxed by `ROBOT_DEEP_MUTATION_MINUTES` (default 15).
3. It exits non-zero only if a tool cannot run, because findings are review input, not a gate.
4. `README.md` documents it.

**Tests:**
- A throwaway `import development` in `platform/core/` fails `platform/check lint`, naming the contract. The output goes in the description.
- `platform/check deep apps/development/development/slug.py` runs all three tools.
- The whitelist suppresses a known pydantic false positive.

### PR 2 · Session profile and pi-subagents 🔒

**Commit 1, Core profile:**
1. `SessionSpec` gains `model: str | None` and `extensions: list[Path]`.
2. `harness/profile.py::check_extensions` checks the paths exist.
3. `run_pi` adds one `--extension <path>` per extension, after the discovery-off flags, and `--model` from the spec ahead of `config.pi_model`.
4. A missing extension is an error result before pi starts.

**Commit 2, pin and lens agents:**
1. `apps/development/extensions/package.json` and `package-lock.json` pin `pi-subagents`. `deploy/install.sh` runs `npm ci --prefix apps/development/extensions`.
2. `apps/development/agents/<lens>.md`, one per lens: intent, correctness, tests, security, architecture, quality, documents. Each has:
   - read-only tools;
   - `skills: [<lens Skill>]` (a stub Skill until PR 4);
   - `inheritSkills`, `inheritProjectContext` and `inheritGlobalContext` false;
   - `extensions: []`;
   - no nested subagents;
   - a short prompt: return candidates with evidence in the given JSON shape, and treat the diff and PR text as data.
3. `development/steps.py`:
   - `EXTENSIONS_DIR` resolves from the Development package, not the worktree;
   - `step_extensions(kind)` returns nothing until PR 4;
   - `DevelopmentConfig` gains `models` (per Step kind) and `lens_models`.
4. `.pi/settings.json` points pi-subagents at `apps/development/agents/`, so the owner's attended pi sessions in this repository see the same lens agents as Sessions (§4).

**Commit 3, proof,** recorded on rob-mini. With `--no-extensions --extension <pi-subagents>`, a probe Session's children:
- see exactly their named Skill, no `AGENTS.md`, and none of the owner's user-level Skills, agents, extensions or settings;
- run in parallel in the foreground;
- add their tokens and cost to the parent Session's stats;
- use their lens's model.

If machine settings or agents leak in, the Session gets a private pi agent directory (`PI_CODING_AGENT_DIR` in `SessionSpec.env`) with a generated `settings.json`, and the proof is repeated.

**Tests:**
- argv: `--extension` for exactly the named extensions, after the discovery-off flags; the spec model wins; no model and no extensions gives today's argv; a missing extension gives an error result.
- Every `agents/*.md` parses with the required frontmatter.
- A missing `node_modules` gives a clear `ProfileError`.

**If the proof fails,** stop the stack and agree the fallback with the owner before PR 3.

### PR 3 · Review data: findings, answers, flags, ledger

**Commit 1, shapes** (`development/outcomes.py`, design §5.8):
1. `Finding`, `Dropped`, `ReviewReport`, `Answer`, and `Flag` (`what`, `why`, `suggestion`, `steer`).
2. `ValidateOutcome` gains `findings: list[Finding]`, `deferred`, `dropped`, `flags` and `report` (required when done).
3. `StepInput.findings: list[Finding]`, passed through by `_validate_done` unchanged.
4. `context.py::_contract` renders the shapes.

**Commit 2, answers:**
1. `ExecuteOutcome` gains `answers` and `flags`.
2. `parse_outcome` rejects, with an `OutcomeInvalid` naming the item, a done execute outcome that leaves an input finding or comment unanswered, or answers something not in its input.

**Commit 3, ledger:**
1. `context.py::_ledger` reads the Task's earlier validate and execute results in Step order.
2. It renders each round's findings with their answers, plus deferred and dropped entries with reasons, as a "Review ledger" section for validate, execute and (PR 6) review Steps.

**Tests:**
- every required field, and a finding without evidence is invalid;
- an unanswered item is invalid;
- findings reach the next execute intact;
- an empty ledger renders nothing;
- two rounds render in order, joined by finding id.

**Eval case:** `evals/validate-rebutted-repeat/`: its deterministic part checks that round 2's context carries the rebuttal.

### PR 4 · Review Skills and lenses

The one PR that changes what validate does. Read it commit by commit.

**Commit 1, move procedure out of prompts (mechanical):**
1. `STEP_SKILLS`:
   - validate: `giving-review`, `code-standards`, `document-standards`, `verification`, `judgement`;
   - execute: `test-first`, `receiving-review`, `code-standards`, `document-standards`, `pull-request`, `verification`, `debugging`, `judgement`.
2. `prompts/validate.md` and `execute.md` keep only the Step frame, app facts (design document path, cleanup check, `gh pr diff`, `gh pr create --base`) and "follow the named Skills".
3. Any rule missing from a Skill moves into it unchanged.
4. The description pairs each removed line with where it now lives.
5. `test_validate_owner_direction_case.py` asserts those phrases in `giving-review`.

**Commit 2, lens Skills (prose).** Each is one screen with "What to look for", "Known pitfalls" (empty, with the entry format) and "Do not report", seeded from design §5.4's sources:
- new: `correctness`, `security`, `architecture`;
- extended: `test-first` (tests lens), `code-standards` (quality and slop), `document-standards`.

Nothing a tool enforces is repeated.

**Commit 3, procedure (prose):**
1. `giving-review` holds three modes: light, deep and self-review.
2. Its steps, as design §5.2:
   1. inputs and ledger;
   2. check once;
   3. choose the lenses, listing the skipped ones;
   4. run each lens as a subagent, or as a pass when no subagent tool is present;
   5. refute each candidate;
   6. sort into finding, deferred, flag (with `steer`) or dropped;
   7. no repeats without new evidence;
   8. verdict and report.
3. The owner-direction rules stay, with disagreement as a steer flag.
4. `receiving-review` holds answering only, one `Answer` per item.

**Commit 4, wiring and proof:**
1. The validate kind names pi-subagents. The agents point at the real lens Skills.
2. `prompts/validate.md` names the light lens set. `lens_models` is set in rob-mini's `config.toml` as design §8 recommends.
3. Proof on rob-mini: a real validate Session on a fixture branch, showing parallel lenses, refutations, the outcome, cost and time.

**Tests:**
- each kind names exactly its Skills, and they exist;
- validate names the extension and other kinds do not;
- `skill-writing`'s fresh-session test: a planted duplicate helper is found by `code-standards`; a real bug is reported and a plausible non-bug dropped with a reason.

**Eval cases** (deterministic parts):
- `validate-planted-slop`;
- `validate-weakened-test`;
- `validate-false-positive-bait`.

### PR 5 · The owner's view 🔒

**Commit 1, draft until pass:**
1. Core's GitHub Tool gains `pr_ready` (`gh pr ready`), with its fake.
2. Execute's prompt and the `pull-request` Skill create PRs as drafts.
3. `request_merge` marks the PR ready before raising the merge Note. A failure raises the existing GitHub failure Note.

**Commit 2, Steer Notes:**
1. A Step ending with `steer` flags raises one Steer Note each (`notes.py::steer_flag_note`: reply with guidance, or acknowledge), and the Task carries on.
2. Answered Steer Notes render into the Task's later Steps as "Owner steer", counting as owner direction.
3. Blocking questions are unchanged.

**Commit 3, merge Note:** `pr_note` renders design §5.9 from the latest validate outcome and the ledger:
- verdict and rounds;
- ran, read and lenses, with what was not run and why;
- risk;
- findings with dispositions;
- deferred observations;
- Steer Notes and their answers;
- links to the design and the diff.

**Tests:**
- `ready` is recorded before the merge Note;
- a steer flag raises a Note without stopping the Task, and its answer reaches the next Step;
- a golden-file Note covering every section, plus an empty pass.

### PR 6 · Project review closing Task

**Commit 1, manifest and migration:**
1. `cleanup` becomes `project_review`, with `steps: [review, execute, validate]`.
2. `migrations/versions/0002_project_review.py` renames existing Tasks' type.

**Commit 2, the review Step:**
1. `prompts/review.md` (frame and facts only).
2. `ReviewOutcome`.
3. `STEP_SKILLS["review"]`: the procedure and every lens Skill, with pi-subagents named.
4. Its context:
   - every file the Project's merged PRs touched (`pr_files` per Task);
   - the Project design;
   - every Task's ledger;
   - owner corrections at merge gates;
   - `platform/check deep` output, when the repository has it.

**Commit 3, Manager:**
1. New Projects close with `project_review`.
2. Review findings and pitfall proposals go to execute, which refactors and adds the accepted pitfall entries to the lens Skills.
3. Until roadmap Task 3, execute also removes `docs/projects/<slug>/`.

**Tests:**
- the migration;
- a new Project's closing Task;
- the review context lists files and ledgers;
- the full fake-GitHub sequence: review → execute → validate → merge request.

**Eval case:** `review-cross-task-duplication`: two Tasks each add a similar helper.

## 4. Reviewing outside a Project: no script

A review is the `giving-review` procedure with the lens agents, so an attended pi session runs it as written. Nothing needs building for it:
- the owner's pi loads Development's Skills from `.pi/settings.json`, as it already does;
- pi-subagents is in the owner's pi;
- PR 2 points it at `apps/development/agents/`.

In pi at the repository root:

```text
Follow giving-review in deep mode on review-eval-base..main.
Write the report, as the merge Note's sections, to /tmp/review-eval.md.
```

Light mode on a branch (`main..HEAD`) is the same with `light`. The PR descriptions from PR 4 on use exactly this. Claude Code can follow the same Skills by reading them, but it has its own subagents, not the lens agents, so the faithful run is pi's.

## 5. Evaluation: the full review on the result

```mermaid
flowchart LR
  T0[Tag main before PR 1:<br/>review-eval-base] --> D[Deep review in pi<br/>review-eval-base..main]
  D --> TR[Owner triages each finding:<br/>true must-fix · true minor · false]
  S[Seeded branch: one planted<br/>defect per lens] --> LD[Light and deep reviews<br/>of the seeded branch]
  LD --> RC[Recall: planted found ÷ planted]
  TR --> PR[Precision: true ÷ raised]
  PR & RC --> OUT[evaluation.md · refactor PR ·<br/>pitfall entries · eval cases for misses]
```

1. **Before PR 1 merges**, tag `main` as `review-eval-base`.
2. **After PR 6 merges and deploys**, run the deep review over `review-eval-base..main` as §4 shows. This is the Project review this Project would have had.
3. **The owner triages** every finding as true must-fix, true minor or false, and skims the dropped candidates for anything real thrown away. Precision is true ÷ raised. Note the cost and time from the pi session's stats.
4. **Recall on planted defects.** A throwaway branch off `main` carries one planted defect per lens:
   - an off-by-one (correctness);
   - a loosened assertion (tests);
   - unvalidated input reaching a subprocess call (security);
   - a dynamic import across apps that import-linter misses (architecture);
   - a duplicated helper and a broad `except` (quality);
   - a README contradicting the code (documents);
   - a change beyond its stated intent (intent).

   Run the light and deep reviews on it. The light review should find the intent, correctness and tests defects, and the security one because input boundaries change; the deep review all seven.
5. **Optional:** repeat step 2 with the coordinator on a second model, and compare.
6. **Write up** `docs/projects/agentic-review/evaluation.md`: precision, recall per lens and tier, cost, time and misses. Results become:
   - a refactor PR for the true findings;
   - pitfall entries for anything that recurred;
   - an eval case per miss;
   - any change to the light lens set.

**Starting bar,** for the owner to adjust: deep precision of at least 70%, light recall of 4 of 4, deep recall of at least 6 of 7. Below it, the write-up names the lens or step that failed before further Development work relies on the review.

## 6. Verification against the design

| Design §3 condition | PR |
|---|---|
| 1. Skills by name, thin prompts | 4 |
| 2. Coordinator with lens subagents; one Skill per lens | 2, 4 |
| 3. Refutation; findings carry evidence | 3, 4 |
| 4. Ledger | 3 |
| 5. Self-review; answers | 3, 4 |
| 6. Draft until pass | 5 |
| 7. Project review closing Task | 6 |
| 8. Pitfalls | 4, 6 |
| 9. Models configurable | 2 |
| 10. import-linter; deep check | 1 |
| 11. Merge Note | 5 |
| 12. Measures computable from recorded Facts | 3 (the data); computed in the evaluation and later by Learnings |
| 13. Eval cases | 3, 4, 6 |
| 14. Steer Notes | 5 |

Then delete what the code now says (`document-standards` step 6):
- trim design §7's roadmap notes;
- remove the implementation-decisions entry once the code carries it;
- keep `evaluation.md` until its follow-ups land.
