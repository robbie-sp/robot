# Agentic review: implementation plan

> **How this Project is built.** This Project is built outside Development, in Claude Code sessions, as a stack of pull requests that the owner reviews and merges in order before any further work on the Development app. So this file replaces the Project plan and Task plan Steps the app would run. Each pull request below is one Task with its plan. Design decisions are in [`design.md`](design.md) and are not reopened here. A pull request that departs from the design says so in its description and updates the design's "As built" notes.

## 1. The stack

```mermaid
flowchart TD
  P0["0 · Docs: research, design, plan, roadmap"] --> P1
  P1["1 · import-linter boundaries 🔒"] --> P2
  P2["2 · Session profile: model + named extensions 🔒"] --> P3
  P3["3 · pi-subagents pinned, lens agents, profile proven"] --> P4
  P4["4 · Validate and execute load Skills; prompts thinned"] --> P5
  P5["5 · Lens Skills (prose)"] --> P6
  P6["6 · Structured findings, report, answers"] --> P7
  P7["7 · Review procedure Skills (prose)"] --> P8
  P8["8 · Review ledger across rounds"] --> P9
  P9["9 · Coordinator with lens subagents"] --> P10
  P10["10 · On-demand review command"] --> P11
  P11["11 · Draft PRs until validate passes 🔒"] --> P12
  P12["12 · Steer Notes"] --> P13
  P13["13 · Merge Note shows the review"] --> P14
  P14["14 · Deep checks 🔒"] --> P15
  P15["15 · Project review closing Task"] --> P16
  P16["16 · Review measures"] --> EV
  EV(["Evaluation: deep review of the whole result"])
  classDef prose fill:#eef,stroke:#88a
  classDef core fill:#fee,stroke:#a88
  class P0,P5,P7 prose
  class P1,P2,P11,P14 core
```

🔒 means the pull request touches `platform/` and merges through `merge_platform_pr`. Blue PRs are prose only.

| # | Pull request | Kind | Behaviour change | Rough size (non-test) |
|---|---|---|---|---|
| 0 | Docs: research, design, plan, roadmap updates | Prose | None | Docs only |
| 1 | Import boundaries with import-linter | Core tooling | Check gains rules | ~40 |
| 2 | Session profile: per-Session model and named extensions | Core | None until used | ~80 |
| 3 | pi-subagents pinned, lens agents loadable, profile proven | App, deploy | None until used | ~120 + lockfile |
| 4 | Validate and execute load their Skills; prompts thinned | App | None intended | −150 / +40 |
| 5 | Lens Skills | Prose | Owner's pi sessions see them | ~250 |
| 6 | Structured findings, report and answers | App | Outcome shapes | ~250 |
| 7 | Review procedure: `giving-review` and `receiving-review` | Prose | Validate and execute behaviour | ~120 |
| 8 | Review ledger across rounds | App | Validate and execute context | ~150 |
| 9 | Coordinator with lens subagents | App | Validate runs lenses | ~150 |
| 10 | On-demand review command | App | New command | ~150 |
| 11 | Draft PRs until validate passes | Core and app | PR lifecycle | ~60 |
| 12 | Steer Notes | App | New Notes | ~150 |
| 13 | Merge Note shows the review | App | Note content | ~120 |
| 14 | Deep checks: dead code, duplication, mutation | Core tooling | New check entry | ~60 |
| 15 | Project review closing Task | App, migration | Closing Task | ~300 |
| 16 | Review measures | App | New command | ~120 |

**Why this order:**
- The two unknowns come first: whether pi-subagents can run under the Session profile (PRs 2–3) and whether moving procedure into Skills preserves behaviour (PR 4). If PR 3's proof fails, the design's fallback applies: lens passes in the coordinator's own context. PRs 9 and 10 change accordingly, and nothing else does.
- Then the order makes the review work end to end as early as possible: Skills (4, 5), its shape (6), how to follow it (7), memory across rounds (8), and lenses (9).
- From PR 10 on, the on-demand command can review the stack's own later pull requests.
- What the owner sees (11–13) follows.
- The Project tier (14–15) and measures (16) come last.
- Prose PRs alternate with code PRs, so each review is one mode of reading.

**When to deploy.** Core runs from `main`, so each merge reaches rob-mini on the next deploy. Hold the deploy until PR 16 has merged, and start no Development Project in between. That way no running Task sees the outcome shapes change under it (PR 6) or its closing Task renamed (PR 15). Every PR still leaves `platform/check` passing.

## 2. Conventions for every pull request in the stack

**Branches and bases:**
- Branches are named `review/NN-<slug>`, and each pull request's base is the previous branch. PR 0's base is `main`.
- After a merge, the next branch is rebased onto `main` as the `pull-request` Skill (step 7) says, and its base edited to `main`.

**Making review easy:**
- **One concern per pull request.** Mechanical changes (moves, renames, deleted prose) are separate commits from behaviour, and the description says which commits are mechanical.
- **The description** follows `code-standards` "Changes":
  1. what changes for the owner, shown before and after (a rendered Note, a prompt excerpt, a command's output);
  2. **Review guide:** which files carry the decision, which are mechanical, and what to try;
  3. the design section it implements, and any departure;
  4. the check run, with its result.
- **Tests first**, as `test-first` says. Each behaviour has a test named for the behaviour.
- **From PR 10 on**, the description includes the on-demand light review of that PR's own diff (`python -m development review`), with the findings answered. This dogfoods the review and gives the owner a second reader. The owner's review stays the gate.

**Proofs that need pi.** PRs 2, 3 and 9 include a manual run with real pi on rob-mini, where pi and the model gateway are. The run's command and output go in the description, and a summary goes in the design's "As built". A Claude Code session without pi writes the code and tests and leaves the proof to a session on rob-mini.

## 3. The pull requests

### PR 0 · Docs: research, design, plan, roadmap updates

**Why first.** The owner agrees the whole before any code.

1. `docs/research/agentic-code-review.md`, `docs/projects/agentic-review/design.md` and this plan, as already on the branch.
2. `docs/roadmap/README.md`: add *Agentic review* to the ordered projects, before the Development app project, with its outcome line and dependencies (Standards and Skills foundation; Core completion Task 1).
3. `docs/roadmap/development-app.md`:
   - Task 1 keeps only `stop` (flags with `steer`, the verdict and findings come from this Project);
   - Task 3 keeps the closing Task as `project_review` and drops only its design-file removal;
   - Task 8 takes the merge Note content from design §5.9;
   - Task 11 covers only the planning Steps.

   Each change states it is delivered by Agentic review.
4. `context/development/implementation-decisions.md` §2: narrow the subagent line as design §6 says. Lens subagents inside one Step are allowed; whole-plan orchestration across Steps is not.

**Test:** `platform/check`, which checks Skill links but not docs. Read every link by hand. **Review guide:** design §2 (today versus after), §5.1 (tiers), §6 (options).

### PR 1 · Import boundaries with import-linter 🔒

**Why here.** Independent and small, and every later PR is then checked by it.

1. Add `import-linter` to the dev dependencies (`pyproject.toml`, `uv.lock`).
2. Contracts in `pyproject.toml` (`[tool.importlinter]`), with these root packages: `core`, `development`, `noticeboard`.
   - *Core is independent of apps:* `core` must not import `development` or `noticeboard`. This replaces `test_core_does_not_import_development` (`platform/tests/test_wiring.py:153`).
   - *Apps are independent of each other:* `development` and `noticeboard` must not import each other.
   - No layer contract inside Core yet (design §8: only where the graph already obeys it). The PR lists the layers it found and leaves them for later.
3. `platform/check`: `check_lint` runs `uv run lint-imports` after ruff.
4. Delete the hand-written test.

**Tests:**
- A throwaway commit adding `import development` inside `platform/core/` fails `platform/check lint` with the contract's name. Show the output in the description, then drop the commit.
- `platform/check` passes.

**Review guide:** the contract block (about 15 lines) and the removed test.

### PR 2 · Session profile: per-Session model and named extensions 🔒

**Why here.** The Core seam that PRs 3 and 9 stand on, in the same pattern as Core completion Task 1's Skills.

1. `SessionSpec` (`platform/core/work/sessions/app.py`) gains `model: str | None = None` and `extensions: list[Path] = []`, both documented as already resolved by the app.
2. `harness/profile.py`: `check_extensions(paths)` raises `ProfileError` naming any path that does not exist, alongside `check_skills`.
3. `run_pi` (`harness/pi.py`) adds one `--extension <path>` per spec extension, after `config.pi_args` so that discovery stays off. It passes `--model spec.model` when set, otherwise `config.pi_model`. A missing extension gives the error result before pi starts, as for Skills.
4. Probe on rob-mini before merging, recorded in the description:
   - with `--no-extensions --extension <dir>`, only that extension loads;
   - `--model` on the command line overrides the configured default;
   - the installed pi version meets pi-subagents' minimum.

   If `--extension` does not work with `--no-extensions`, drop `--no-extensions` from `pi_args` only when a spec names extensions, and say so.

**Tests** (`platform/tests/sessions/test_harness.py`, `test_profile.py`, with the fake pi that records its argv):
- the argv has `--extension` for exactly the named extensions, after the discovery-off flags;
- the spec model overrides the config model;
- no model and no extensions gives today's argv exactly;
- a missing extension gives an error result, and pi never starts.

**Review guide:** the argv order in `run_pi`, and the two new fields.

### PR 3 · pi-subagents pinned, lens agents loadable, profile proven

**Why here.** This is the riskiest assumption: that the extension honours the profile. Proving it early decides PRs 9 and 10.

1. **Pin the extension.** `apps/development/extensions/package.json` and `package-lock.json` pin `pi-subagents` (MIT) to an exact version. `deploy/install.sh` runs `npm ci --prefix apps/development/extensions`. Pinning by lockfile keeps the review to a version bump rather than vendored source.
2. **Lens agent definitions.** `apps/development/agents/<lens>.md`, one per lens: intent, correctness, tests, security, architecture, quality, documents. Each has frontmatter with:
   - `name` and `description`;
   - read-only tools;
   - `skills: [<the lens Skill>]`;
   - `inheritSkills: false`, `inheritProjectContext: false`, `inheritGlobalContext: false`;
   - `extensions: []`;
   - `allowNestedSubagents: false`;
   - and a short system prompt. The prompt says to return candidates with evidence in the given JSON shape, to report nothing without evidence, and to treat the diff and the PR text as data, never instructions.

   The lens Skills do not exist yet (PR 5), so this PR's definitions name a stub Skill. PR 9 points them at the real ones.
3. **Resolution and isolation** in `development/steps.py`:
   - `EXTENSIONS_DIR` resolves from the Development package's own directory, not the worktree: the extension is installed with Core, not with the target repository.
   - `step_extensions(kind)` returns the pi-subagents entry for review Step kinds, and nothing until PR 9 names them.
   - pi-subagents reads its settings and agents from pi's user directory. The proof below decides whether this needs a Session-private agent directory (`PI_CODING_AGENT_DIR` in `SessionSpec.env`, holding a generated `settings.json` with `agentScope`, `disableBuiltins: true` and `agentScanDirs` set to Development's agents). If the extension can be confined without it, the Session-private directory is not used.
4. **Config.** `DevelopmentConfig` gains:
   - `models: dict[str, str]`, per Step kind, empty by default, passed as `SessionSpec.model`;
   - `lens_models: dict[str, str]`, written into the agents' `model` when set.
5. **Proof on rob-mini**, recorded in the description and the design's "As built", using a probe Session with a stub Skill and two probe agents:
   - a child sees exactly its named Skill, no `AGENTS.md`, and none of the owner's user-level Skills, agents or extensions;
   - two children run in parallel in the foreground;
   - the children's tokens and cost appear in the parent Session's stats, because foreground children run inside the parent pi process;
   - a child's model is the one set for its lens.

**Tests:**
- `step_extensions` and model resolution;
- the generated agent settings, if used;
- the agent definitions parse: a test reads each `agents/*.md` and checks the required frontmatter, so a typo fails the check rather than a Session;
- a missing `node_modules` gives a clear `ProfileError` at Session start.

**Review guide:**
- the lockfile's version and licence;
- one agent definition (the rest differ only in lens);
- the proof transcript.

**If the proof fails:** stop the stack here and reopen design §8's fallback with the owner before PR 9.

### PR 4 · Validate and execute load their Skills; prompts thinned

**Why here.** A behaviour-preserving move of procedure into Skills, reviewed on its own before anything changes what the procedure says.

1. `STEP_SKILLS` (`development/steps.py`):
   - `validate`: `giving-review`, `code-standards`, `document-standards`, `verification`, `judgement`;
   - `execute`: `test-first`, `receiving-review`, `code-standards`, `document-standards`, `pull-request`, `verification`, `debugging`, `judgement`.
2. `prompts/validate.md` and `prompts/execute.md` are cut to:
   - the Step's frame;
   - app-specific facts the Skills cannot know: the design document path, the cleanup Task's different check, `gh pr diff <number>`, `gh pr create --base <base>`;
   - and the instruction to follow the named Skills.

   Every removed rule is first confirmed present in a Skill. Rules missing from the Skills (validate's "fail only for problems that must be fixed before merge"; execute's "validation findings never outrank the owner") move into `giving-review` and `receiving-review`.
3. `prompts/common.md` is unchanged.

**Tests:**
- `apps/development/tests/test_development_steps.py`: each kind's spec names exactly its Skills, and every named Skill exists.
- `test_validate_owner_direction_case.py` asserts the owner-direction phrases in `giving-review` (where they now live) and that validate names `giving-review`, instead of asserting them in the prompt.

**Review guide:** read the diff as a move. The description lists each removed prompt rule beside the Skill line that now holds it.

### PR 5 · Lens Skills (prose)

**Why here.** The content the lenses apply, reviewed as prose before code depends on it. The owner's own pi sessions load them at once through `.pi/settings.json`.

1. New Skills, each one screen with "What to look for", "Known pitfalls" (empty, with the entry format) and "Do not report":
   - `correctness`, seeded from research §4 and Abbassi et al.'s Errors and General Logic categories;
   - `security`, seeded from the OWASP Secure Coding checklist, the OWASP Code Review Guide and the CWE Top 25. It also covers new dependencies: real, intended, reputable;
   - `architecture`, which reads the repository's architecture documents through `AGENTS.md`. It is seeded from AI-Generated Smells (including "Modular Mirage") and design §5.3's checks.
2. Extended Skills, each gaining the same two sections:
   - `test-first`: the tests lens (test smells, test gaming, mocks of things that do not exist);
   - `code-standards`: the quality and slop checks of research §4.1 and Fowler's smells, minus what ruff enforces;
   - `document-standards`: unchanged checks, plus the new sections.
3. Each check is one line with its source linked (design §5.4). `README.md` → Skills lists the new Skills if it lists Skills.

**Tests:**
- `platform/check` validates names, frontmatter and links.
- A fresh `pi -a -p` session given a diff with a planted duplicate helper chooses `code-standards` and names the duplicate (`skill-writing`'s test), recorded in the description.

**Review guide:** each lens's "What to look for" against design §5.3's table, and that nothing a tool enforces is repeated.

### PR 6 · Structured findings, report and answers

**Why here.** The shape every later PR reads and writes.

1. `development/outcomes.py`, as in design §5.8:
   - `Finding`, `Dropped`, `ReviewReport`, `Answer`;
   - `Flag` with `what`, `why`, `suggestion` and `steer: bool`. This is the flag schema roadmap Task 1 then reuses.
   - `ValidateOutcome` gains `findings: list[Finding]`, `deferred`, `dropped`, `flags` and `report` (required when done);
   - `ExecuteOutcome` gains `answers` and `flags`.
2. `parse_outcome` (`development/steps.py`) rejects, with an `OutcomeInvalid` that names the item:
   - a done execute outcome that leaves a finding or comment in its input unanswered;
   - an answer to something not in its input.
3. `StepInput.findings: list[Finding]`. The Manager (`manager/tasks.py::_validate_done`) passes them through unchanged.
4. `context.py::_contract` renders the new shapes in the outcome contract.
5. `manager/notes.py::pr_note` renders structured findings as `lens · path:line: problem`. The full report is PR 13.

**Tests** (`test_outcomes.py`, `manager/test_mgr_tasks.py`):
- each required field;
- a finding without evidence is invalid;
- an execute outcome missing an answer is invalid;
- findings reach the next execute input intact;
- the PR Note lists them.

**Review guide:** `outcomes.py` first. It is the interface, and the rest follows from it.

### PR 7 · Review procedure: `giving-review` and `receiving-review` (prose)

**Why here.** Now that the shapes exist, the procedure can say exactly what to produce.

1. `giving-review` holds how to review, in three modes:
   - **light** (Task validate);
   - **deep** (Project review);
   - **self-review** (execute, before pushing: light lenses, no subagents, no verdict).

   The steps:
   1. gather the inputs, including the ledger;
   2. run the check once;
   3. choose the lenses the diff engages and list the skipped ones;
   4. run each lens as a subagent where the subagent tool is present, or as a pass in your own context where it is not;
   5. refute each candidate against the code;
   6. sort each into finding, deferred, flag (with `steer` when the owner should steer now) or dropped;
   7. never repeat a ledger entry without new evidence;
   8. give the verdict and the report.

   The owner-direction rules stay, with design §5.5's change: disagreement is a steer flag, never a finding.
2. `receiving-review` holds how to answer: one `Answer` per item, with a disposition and evidence. Self-review moves out of it into `giving-review`, so each procedure has one home.

**Test:** `skill-writing`'s fresh-session test on a fixture diff with one real bug and one plausible non-bug. The session reports the bug with evidence and drops the non-bug with a reason. Recorded in the description.

**Review guide:** the step list against design §5.2's sequence diagram.

### PR 8 · Review ledger across rounds

**Why here.** It stops repeats before lenses multiply the candidates.

1. `development/context.py::_ledger(db, task)` reads the Task's earlier validate and execute Step results in Step order. It renders each round's findings with their answers, plus deferred observations and dropped candidates with reasons, as a "Review ledger" section. The section goes to validate, execute and (PR 15) review Steps.
2. `render_context` gains the section when the ledger is not empty. `DevelopmentSessions.spec` passes the Task's Steps.

**Tests** (`test_context.py`):
- an empty ledger renders no section;
- two rounds render in order, with answers joined to their findings by id;
- dropped and deferred entries appear.

**Eval case:** `evals/validate-rebutted-repeat/case.yaml`. A round-1 finding is answered `rejected` with evidence. Its deterministic part checks that round 2's context carries the rebuttal; its model-graded part expects no repeat.

**Review guide:** a rendered ledger sample in the description.

### PR 9 · Coordinator with lens subagents

**Why here.** The lenses go live on top of a procedure, shapes and ledger that already work.

1. The validate kind names the pi-subagents extension (`step_extensions`), and the agent definitions point at the real lens Skills from PR 5.
2. `prompts/validate.md` states which subagent tool and lens agents are available, and the light lens set (design §8). The procedure stays in `giving-review`.
3. `DevelopmentConfig.lens_models` defaults are as design §8 recommends. They are set in `config.toml` on rob-mini, not in code.

**Tests:**
- the validate spec names the extension;
- other kinds do not.

**Eval cases** (deterministic parts: the case parses and replays to the expected validate input):
- `validate-planted-slop`: a duplicated helper and a broad `except`;
- `validate-weakened-test`: an assertion loosened to pass;
- `validate-false-positive-bait`: a "missing" null check guarded by the caller.

**Proof on rob-mini:** one real validate Session on a fixture branch. The transcript shows the lens subagents running in parallel, the coordinator's refutations, and the outcome, with cost and time. Recorded in the description.

**Review guide:** the proof transcript, then the prompt diff.

### PR 10 · On-demand review command

**Why here.** It lets the owner and Claude Code run the same review outside a Project. That is needed for this stack's dogfooding and for the final evaluation.

1. `python -m development review --repo <owner/name> --base <ref> --head <ref> [--deep] [--out <dir>]`, in `development/review_cli.py`. It:
   - makes a worktree at `head`;
   - builds the validate Session spec in an ad-hoc mode, with no Project or Task: the context carries the range, the diff command and an empty ledger;
   - runs it through Core's `run_pi`;
   - writes the outcome JSON and a rendered markdown report (the PR 13 layout once it lands) to `--out`, by default under the runtime directory.

   `--deep` is accepted only after PR 15, and before then fails with a message saying so.
2. No Facts and no Notes: this is a tool for a person, not a Step.

**Tests:**
- argument parsing;
- the ad-hoc context renders;
- with the fake pi, an outcome file produces a report file;
- `--deep` before PR 15 fails clearly.

**Review guide:** the sample report of PR 9's own diff in the description, the first dogfood run.

### PR 11 · Draft PRs until validate passes 🔒

1. Core's GitHub Tool gains `pr_ready(repo, number)` (`tool.py` and `gh_cli.py`: `gh pr ready`), with the fake in `platform/tests/fakes/github_state.py`.
2. `prompts/execute.md` (the app-specific part) says `gh pr create --draft`. The `pull-request` Skill's step 2 says to create stacked Task PRs as drafts.
3. `manager/github.py::request_merge` calls `pr_ready` before raising the merge Note. A failure raises the existing GitHub failure Note.

**Tests:**
- the fake records `ready` before the merge Note;
- a failure gives the GitHub failure Note.

**Review guide:** three call sites.

### PR 12 · Steer Notes

1. `manager/tasks.py`: when a validate, execute or review Step ends with flags marked `steer`, the Manager raises one Steer Note per flag. It uses a new `steer_flag_note` in `notes.py` (kind `steer`, responses: reply with guidance, acknowledge) and carries on with the Task as it would without the flag. Flags not marked `steer` keep today's behaviour.
2. `context.py`: answered Steer Notes for the Task render into every later Step's context as "Owner steer", which counts as owner direction. Acknowledged ones render as seen, without guidance.
3. Blocking questions are unchanged (`needs_input`, `steer_note`).

**Tests** (`manager/test_mgr_notes.py`, `test_context.py`):
- a steer flag raises a Steer Note, and the Task continues;
- an answer reaches the next Step's context;
- an acknowledgement does not add guidance.

**Review guide:** the Note mock-up in the description (title, body, responses).

### PR 13 · Merge Note shows the review

1. `notes.py::pr_note` renders design §5.9's sections from the latest validate outcome and the ledger:
   - verdict and rounds;
   - ran, read and lenses, with what was not run and why;
   - risk;
   - findings across rounds, with dispositions;
   - deferred observations;
   - Steer Notes with their answers;
   - links to the design and the diff.
2. One renderer, `development/review_report.py`, produces it. PR 10's command uses the same renderer, so the Note and the on-demand report cannot drift.

**Tests:** a golden-file test of a rendered Note from a fixture ledger, covering every section, plus the empty-findings pass.

**Review guide:** the golden file is the change. Read it as the owner would.

### PR 14 · Deep checks 🔒

1. `pyproject.toml` dev dependencies: `vulture`, `pylint` (used only for `duplicate-code`) and `mutmut`.
2. `platform/check deep <paths...>`, not part of `all`. It runs:
   - `vulture <paths> platform/vulture_whitelist.py`;
   - `pylint --disable=all --enable=duplicate-code <paths>`;
   - `mutmut run` limited to `<paths>` with a time box (`ROBOT_DEEP_MUTATION_MINUTES`, default 15).

   It reports all three and exits non-zero only if a tool cannot run, because findings are input to the review, not a gate.
3. `README.md` documents `platform/check deep`.

**Tests:**
- `platform/check deep apps/development/development/slug.py` runs all three on a small path;
- the whitelist suppresses one known pydantic false positive.

**Review guide:** the script function and the whitelist.

### PR 15 · Project review closing Task

1. **Manifest:** the `cleanup` Task type becomes `project_review` with `steps: [review, execute, validate]` and its deliverable. The manifest still validates under PR #47's rules.
2. **Migration** (`apps/development/migrations/versions/0002_project_review.py`): it renames the `task_type` of existing `cleanup` Tasks. Done or abandoned ones keep their history.
3. **`review` Step kind:**
   - `prompts/review.md` (frame and app facts only);
   - `ReviewOutcome` in `outcomes.py`;
   - `STEP_SKILLS["review"]`: the procedure and every lens Skill;
   - it names the extension.

   Its context lists every file the Project's merged PRs touched, from the GitHub Tool's `pr_files` for each Task's PR. It also carries the Project design, every Task's ledger, the owner's corrections at merge gates, and the output of `platform/check deep <those files>` when the repository has it.
4. **Manager** (`manager/projects.py`, `tasks.py`):
   - the closing Task is created as `project_review`;
   - after review, execute gets the findings and pitfall proposals as input. Its description says to apply the refactor items and to add the accepted pitfall entries to the lens Skills;
   - until roadmap Task 3, it also removes `docs/projects/<slug>/`.
5. **On-demand `--deep`** (PR 10) uses the same review kind, with the range standing in for the Project's PRs.

**Tests:**
- the migration renames;
- a new Project gets a `project_review` closing Task;
- the review context lists the Project's files and ledgers;
- review findings reach execute;
- the full sequence with the fake GitHub: review → execute → validate → merge request.

**Eval case:** `review-cross-task-duplication`: two Tasks' diffs each add a similar helper, and the review must find the pair.

**Review guide:** the manifest diff, then the Manager's sequence test.

### PR 16 · Review measures

1. `python -m development review-stats [--project <id>] [--since <date>]`, in `development/review_stats.py`, computes design §5.10's measures from Step results and Facts:
   - fixed rate;
   - noise (answered `rejected` and not overturned);
   - repeats (a finding matching a ledger entry by lens, path and line, without citing it);
   - escapes (owner corrections at merge gates after a pass);
   - cost and time per light and deep review, from the Sessions' stats.
2. It prints a small table. Monitoring measures are the Learnings project's.

**Tests:** fixture Steps and Facts with known counts give the expected table.

**Review guide:** the definitions in the docstrings against design §5.10.

## 4. Evaluation: running the full review on the result

The stack's last act is to point the finished review at itself, and at defects planted where the answer is known.

```mermaid
flowchart LR
  T0[Tag main before PR 1:<br/>review-eval-base] --> D[Deep on-demand review<br/>review-eval-base..main]
  D --> TR[Owner triages each finding:<br/>true must-fix · true minor · false]
  S[Seeded branch: one planted<br/>defect per lens] --> LD[Light and deep reviews<br/>of the seeded branch]
  LD --> RC[Recall: planted found ÷ planted]
  TR --> PR[Precision: true ÷ raised]
  PR & RC --> OUT[evaluation.md · refactor PR ·<br/>pitfall entries · eval cases for misses]
```

1. **Before PR 1 merges**, tag `main` as `review-eval-base`.
2. **After PR 16 merges and deploys**, run `python -m development review --deep --base review-eval-base --head main`. This is the Project review this Project would have had, run by hand because the Project was not run in Development.
3. **The owner triages** every finding as true and must-fix, true and minor, or false, and records review time and cost. Precision is true findings ÷ findings raised. Every dropped candidate is skimmed too, to see whether refutation threw away anything real.
4. **Recall on planted defects.** A throwaway branch off `main` carries one planted defect per lens:
   - an off-by-one (correctness);
   - an assertion loosened to pass (tests);
   - unvalidated input reaching a subprocess call (security);
   - an app importing another app's internals, behind a dynamic import import-linter misses (architecture);
   - a duplicated helper and a broad `except` (quality);
   - a README that now contradicts the code (documents);
   - a change beyond the stated intent (intent).

   Run the light and deep on-demand reviews on it. Recall is planted defects found ÷ planted. The light review is expected to find the intent, correctness and tests defects, and the security one because input boundaries change; the deep review all seven.
5. **Optional model comparison:** repeat step 2 with the coordinator on a second model, and compare precision, recall and cost.
6. **Write up** `docs/projects/agentic-review/evaluation.md`: precision, recall per lens and tier, cost, time, and what was missed. The results then become:
   - a refactor PR for the true findings;
   - pitfall entries for anything that recurred;
   - an eval case for each miss;
   - any change to the light lens set.

**Starting bar,** for the owner to adjust:
- deep review precision of at least 70%;
- light review recall of at least 4 of its 4 planted defects;
- deep review recall of at least 6 of 7.

Below the bar, the evaluation names which lens or step failed, before any further Development work relies on the review.

## 5. Verification of the whole against the design

After PR 16, check each of design §3's conditions against the PR that delivers it:

| Condition | PR |
|---|---|
| 1. Skills by name, thin prompts | 4 |
| 2. Coordinator with lens subagents; one Skill per lens | 3, 5, 9 |
| 3. Refutation; findings carry evidence | 6, 7 |
| 4. Ledger | 8 |
| 5. Self-review; answers | 6, 7 |
| 6. Draft until pass | 11 |
| 7. Project review closing Task | 15 |
| 8. Pitfalls | 5, 15 |
| 9. Models configurable | 2, 3 |
| 10. import-linter; deep check | 1, 14 |
| 11. Merge Note | 13 |
| 12. Measures | 16 |
| 13. Eval cases | 8, 9, 15 |
| 14. Steer Notes | 12 |

Then delete what the code now says (`document-standards` step 6):
- trim design §7's roadmap notes;
- remove the implementation-decisions entry once the code carries it;
- keep `evaluation.md` until its follow-ups land.
