# Standards and Skills foundation: design

## Task 1: AGENTS.md and README

### Plan

1. **Settle the legacy-routine question first** (decision below): keep `CLAUDE.md` as a symlink to `AGENTS.md`.
2. `git mv CLAUDE.md AGENTS.md`, then trim it to the light form in decisions §5: what the repository is, the layout, routing to `README.md`, `context/` and `robot/ARCHITECTURE.md`, and the no-duplication rule. Keep the legacy domain routing (domain `CONTEXT.md`, request flow pointer, persistent-state pointer) as a short section; those are the legacy routines' entry point and have no other home. Do not copy any content that lives in `robot/ARCHITECTURE.md`; link it.
3. `ln -s AGENTS.md CLAUDE.md` and commit it. Note in `AGENTS.md` that the symlink exists only for Claude Code's legacy routines and goes when the domain-migration project retires them.
4. Write `README.md` at the root: one-paragraph description, prerequisites (`uv`, Node), setup (`uv sync`; `npm ci` in `platform/ui`), build/run (how Core and the UI start; take from `deploy/` and `platform/`, verified by running them), check (`platform/check`, what it runs), and a layout table linking to `AGENTS.md` and `context/`. Every command in it is run once while writing.
5. Update every `CLAUDE.md` reference that means "the repo's instructions file":
   - `robot/scripts/requirements.txt` comment (`root CLAUDE.md` → `root AGENTS.md`).
   - `apps/development/development/prompts/common.md` and `execute.md`: name `AGENTS.md` (and the README for build and check) instead of `CLAUDE.md`; `common.md` keeps "AGENTS.md or CLAUDE.md" out, since Claude Code and pi both resolve `AGENTS.md`/the symlink. `cleanup.md`: "the repo's `AGENTS.md`".
   - `fitness/CONTEXT.md` if it refers to the file (grep shows no further hits; re-run `rg CLAUDE.md` at the end).
   - Leave historical mentions that describe the rename itself (`docs/roadmap/standards-and-skills-foundation.md`, `docs/projects/create-a-proposed-roadmap-for-robot-that/design.md`, `context/development/implementation-decisions.md` §5): they are accurate as statements of the change.
6. Check for prompt tests asserting on prompt text (`rg CLAUDE apps/development` found none in Python); run `platform/check`.

**Testing.** No new code. Verify with: `platform/check` passes; `rg -n 'CLAUDE\.md'` leaves only the historical mentions above and the symlink note; `readlink CLAUDE.md` gives `AGENTS.md`; every relative link in `AGENTS.md` and `README.md` resolves (a small `rg`/shell loop over the links); every README command is run from a clean checkout of the branch.

### Design

**Decision: keep a `CLAUDE.md` symlink.** Claude Code reads `CLAUDE.md`, not `AGENTS.md`. The cloud Routines run the domain skills under `.claude/` against this repo, and their instructions (layout, request flow, the no-duplication rule) come from that file. Dropping it silently changes their behaviour, and the only alternative, editing every routine's prompt to read `AGENTS.md`, is manual work in claude.ai for routines that the migration project replaces anyway. A symlink costs nothing, holds one copy of the text (so the no-duplication rule is kept), and is removed with the legacy routines. pi reads `AGENTS.md` and so loads one file, not two. Cost: the roadmap's "done when" says `CLAUDE.md` is gone. This Task satisfies its intent (no content under that name, no references to it) and leaves the link as a recorded, temporary exception; the migration project deletes it. The roadmap and final cleanup Task should say so.

**Why a symlink, not a `@AGENTS.md` stub.** A stub is a second file that can drift and holds an import syntax only Claude Code understands. A symlink is the same bytes.

**Light `AGENTS.md`.** Per decisions §5 it routes rather than explains: repository purpose, layout, and where to read next (README for build and check, `context/specification.md` for vocabulary, `context/platform-architecture.md` before implementation planning, the Development documents, `robot/ARCHITECTURE.md` for the legacy system). Process rules arrive later as Skills (Tasks 4–10), so no process text goes here now; standards are not stated here, to keep the "no standard in two places" criterion.

**README scope.** Build and check only, as decisions §5 says, plus a layout map. It states `platform/check` as the single check and does not restate what CI does (Task 3 adds it). It names no Skills yet; Task 4 adds a pointer when they exist.

**Prompt edits are minimal.** Task 11 rewrites the prompts thin. This Task changes only the file name so no prompt points to a missing file in the meantime.

### As built

Built as planned. `CLAUDE.md` is a symlink to `AGENTS.md`; `README.md` documents setup, build/run, check and layout. Remaining `CLAUDE.md` mentions are the symlink note and the historical ones. Note: `platform/check` fails `test_harness_normal_session` if run inside a Development Session, because inherited `ROBOT_SESSION_ID`/`ROBOT_STEP_ID` leak into the test; unset them to run it.

### As built

Built as planned. `AGENTS.md` keeps the legacy sections and gains a short "Building and checking" pointer and the symlink note. The README's run section also mentions `npm run dev` and `deploy/install.sh`. `rg CLAUDE.md` leaves only the historical mentions, the symlink note, and `fitness/CONTEXT.md`'s statement about the old `fitness/CLAUDE.md` (history, left). `test_harness_normal_session` fails only when `ROBOT_SESSION_ID`/`ROBOT_STEP_ID` are in the environment (as in a Development Session); it passes with them unset, so `platform/check` is clean in a normal shell.

## Task 2: Retire docs/superpowers/

### Plan

1. `git mv docs/superpowers/specs/2026-11-22-desktop-ui-prototype-design.md design/desktop-ui.md`, which leaves `docs/superpowers/` empty. Confirm the folder is gone from disk and from git.
2. Edit `context/platform-architecture.md` §13 (the "Reference design" paragraph). Point its notes link at `../design/desktop-ui.md`.
3. Check the moved file for relative links, and for any text that names its old path or the superpowers workflow. At present it has one: "Output at `design/desktop-ui.html`", which is still true. Fix anything stale.
4. Run `rg -n "docs/superpowers|superpowers/specs"` over the repo. The only hits left should be prose that describes the retirement itself, such as the roadmap, the decisions doc and the design documents. Those are code spans, not links, and they stay as the record. Then run a relative-link check over `context/platform-architecture.md` and `design/desktop-ui.md` to confirm each target exists.
5. Run `platform/check`. This is a docs-only change, so it should pass unchanged.

Testing: there is no code, so the tests are the grep for dangling references, the link-target existence check, and a green `platform/check`.

### Design

- **Beside the prototype, not in §13.** The notes are 55 lines of decisions, screens and non-goals for one prototype. §13 is the architecture, and it should not carry a screen-by-screen proposal. §13 already has a "Reference design" paragraph that links to the notes, so only the link changes. This keeps the "no information duplication" rule.
- **Name and format.** The file is `design/desktop-ui.md`, so it pairs with `desktop-ui.html` by name. The dated, superpowers-style filename goes, because the folder it belonged to is going. The content is kept verbatim apart from fixes from step 3, since this Task is a move and not a rewrite. `git mv` keeps the history.
- **Scope.** The roadmap and the decisions doc mention `docs/superpowers/` as plain text about the retirement. They are left alone, and Task 14 or later edits may reword them. The user-level superpowers package is Task 13 and is out of scope here.

### As built

Done as planned: moved with `git mv`, §13 link fixed, the moved file needed no edits, and the remaining `docs/superpowers` hits are prose about the retirement. `docs/superpowers/` is also listed in `.gitignore` (PR review comment), so superpowers output cannot return. `platform/check` passes. (`test_harness_normal_session` fails only when `ROBOT_SESSION_ID`/`ROBOT_STEP_ID` leak in from a running Session, so it was run with them unset.)

## Task 3: CI and test gate

### Plan

1. **Probe first.** On a clean clone, with `ROBOT_SESSION_ID`/`ROBOT_STEP_ID` unset and no `~/.config`/Core state, run `platform/check` and note anything that needs the host (installed CLIs, a git identity, network, ports). Fix tests that assume the host only if the fix is small; otherwise list the dependency in the relevant job's setup.
2. **Split `platform/check` into parts.** Give the script an optional argument: `platform/check python` (ruff check, ruff format --check, `pyrefly check`, pytest, migrations-check), `platform/check ui` (`npm ci` and `npm run check`), and no argument or `all` runs both, as today. An unknown argument exits non-zero. The commands themselves do not change, so the local single check stays one command. Pyrefly is already a dev dependency, configured under `[tool.pyrefly]`, and run by the script; the plan keeps it in the `python` part and the probe confirms it passes on a clean clone. If the owner meant a stricter configuration, that is a separate change.
3. Add `.github/workflows/check.yml`:
   - Triggers: `pull_request` and `push` to `main`. Top-level `permissions: contents: read`; `concurrency` cancels superseded runs per ref.
   - Three parallel jobs on `ubuntu-latest`, each with `timeout-minutes: 15`:
     - `python`: `actions/checkout`; `astral-sh/setup-uv` with cache keyed on `uv.lock`; `uv sync --locked`; `git config --global user.name/user.email` only if step 1 shows the tests commit; `platform/check python`.
     - `ui`: `actions/checkout`; `actions/setup-node` with the Node major from `platform/ui/package.json` engines (add `.nvmrc` only if none exists) and `cache: npm` on `platform/ui/package-lock.json`; `platform/check ui`. The job needs `uv` only if the script's `ui` path calls it, which it must not.
     - `secrets`: `actions/checkout` with `fetch-depth: 0`; run gitleaks over the pull request's commits (or the pushed range) and fail on any finding. See Design.
   - Pin third-party actions to a major version tag (gitleaks binary to an explicit version).
   - The workflow only calls `platform/check <part>` plus the secrets scan, with no check logic in YAML.
4. Add `.gitleaks.toml` only if the first scan flags known false positives (for example test fixtures); each allowlist entry gets a comment saying why. Otherwise no config file.
5. Make the failing checks block: a failing job gives a failing status by itself. Requiring them to merge is a repository setting (branch protection or a ruleset requiring `python`, `ui` and `secrets` on `main`). The agent cannot and must not change settings, so the Task's PR description tells the owner to enable these three required checks. `README.md` (Checking section) gets one sentence: CI runs `platform/check` parts and a secrets scan on every pull request; `platform/check` locally runs the same code checks.
6. Prove the gate: push the branch and open the PR; confirm all three jobs are green. Push throwaway commits that (a) break a test, (b) introduce a pyrefly type error, (c) introduce a UI type error, and (d) add a fake token-shaped string, to confirm each affects only its own job and turns it red; then revert them. Keep these runs in the PR history.
7. Run `platform/check` (all parts) locally to confirm the branch is clean.

**Testing.** The workflow is the test: green on the PR, and one red run per deliberate failure above. Locally, `actionlint` if available (otherwise YAML parse) on the workflow, and `platform/check python`, `ui` and a bad argument are each run once.

### Design

**Decision: GitHub Actions, not a runner on rob-mini.** The repo is on GitHub (`robbie-sp/robot`), the checks need only `uv`, Node and a gitleaks binary, and hosted runners give a clean machine on every run, which is what a gate needs. A self-hosted runner on rob-mini would execute pull-request code on the machine that holds Core, the stores and credentials, would need maintaining, and shares state with the running platform, so results could depend on it. It would only be needed if the tests required the host. Step 1 tests that assumption; if the tests do need host things, the preferred fix is to install or fake them in CI, and rob-mini is the fallback only if that is not possible. Cost: Actions minutes, and a private repo's free quota is ample for a few short jobs per PR.

**Separate jobs, still one script.** Per feedback, Python, UI and secrets run as separate jobs: a failure names its cause in the PR status list, the jobs run in parallel, and each needs only its own toolchain (no Node in the Python job, no uv in the UI job). The cost is that "passing" is now defined by three names. To keep one source of truth, the parts live in `platform/check` (the script remains the definition of each part, and bare `platform/check` is their union, so local runs and AGENTS.md/README stay unchanged). The YAML never repeats commands. The secrets scan is the exception: it is not in `platform/check` because it needs the git range and a binary that a developer machine may not have; it is a CI-only gate and is documented as such.

**Type checking.** Pyrefly is already the project's Python type checker (dependency, `[tool.pyrefly]` config, and a line in `platform/check`). The `python` job therefore gates on it with no new tooling. The planned deliberate type-error commit proves it blocks.

**Token check.** Use gitleaks, run as the pinned release binary rather than `gitleaks/gitleaks-action`, whose licence key requirement applies to organisation repos and would add a secret to manage. It scans the commits introduced by the PR (`base..head`) and, on `push` to `main`, the pushed range, so old history is not re-judged on every run. If an existing historical finding appears, it is reported to the owner instead of being silently allowlisted. The scan needs full history, hence `fetch-depth: 0`. This job is detection, not prevention: a token that reaches a pushed branch should still be treated as leaked and rotated.

**Reproducibility.** `uv sync --locked` fails if `uv.lock` is stale; `npm ci` (in the script) does likewise for the UI. Python version comes from `pyproject.toml`, not the workflow. Caches are keyed on lockfiles.

**Safety.** Read-only token, no secrets, no `pull_request_target`, so fork or agent branches cannot reach credentials. Development Sessions open PRs from same-repo branches, so `pull_request` covers them; `push` to `main` catches a bad merge.

**Out of scope.** Branch-protection settings (owner), the Playwright visual record (Task 12, which may add a job to this workflow), a stricter pyrefly configuration, and any process Skill text (Tasks 4-10).

### As built

- Revised after owner review of PR #20 ("why a script instead of the recommended actions; are the versions latest; is there a gitleaks action; use the pyrefly and ruff actions; add an all-pass job"). This supersedes the plan's "workflow only calls `platform/check`" and "gitleaks binary" decisions: official actions are preferred where they exist, since they give inline annotations and are maintained by the tool owners.
- `platform/check [all|python|lint|types|tests|ui]`: `lint` (ruff check and format), `types` (pyrefly), `tests` (pytest, migrations-check), `python` is their union, bare/`all` adds `ui`. Unknown argument exits 2. The script stays the local definition; CI duplicates the ruff and pyrefly invocations through their actions (accepted cost, same config in `pyproject.toml`, same versions from `uv.lock`).
- `.github/workflows/check.yml` jobs: `lint` (`astral-sh/ruff-action@v4`, version read from `uv.lock`), `types` (`pyrefly-org/pyrefly@1.5.0` pinned to the locked version, pointed at the `uv sync` venv so imports resolve), `tests` and `ui` (`platform/check`), `secrets` (`gitleaks/gitleaks-action@v3`; no licence needed for a personal-account repo; PR comments disabled so the token stays read-only), and `gate`, which `needs` all five with `if: always()` and fails unless each succeeded.
- Action versions checked against latest releases: checkout v7, setup-node v7, gitleaks-action v3 (floating major tags); `astral-sh/setup-uv` and `ruff-action` publish no floating major tag, so they are pinned to exact `v10.4.0` and `v4.1.0`. The `secrets` job gets `pull-requests: read` because the gitleaks action lists the PR's commits through the API. Pyrefly's action is pinned to the release tag rather than the documented `@main`, for reproducibility.
- The `ui` job also installs uv and syncs, because `npm run check` runs `gen-api.sh`, which calls `uv run`. Node version comes from `.nvmrc` (24); `package.json` has no engines.
- Probe: `platform/check` passes locally with `ROBOT_SESSION_ID`/`ROBOT_STEP_ID` unset; no git identity setup needed so far.
- Owner action: require only the `gate` check on `main` (it covers the rest). Not done by the agent: the deliberate-failure runs (step 6).

## Task 4: Skill layout and loading

### Plan

1. **Probe pi 1.6.0 first.** In a scratch copy of the repo, with a throwaway `apps/development/skills/probe-skill/SKILL.md`, confirm what `docs/settings.md` and `docs/skills.md` say: a project `.pi/settings.json` with `"skills": ["../apps/development/skills"]` (paths resolve from `.pi/`) is discovered recursively, the Skill is listed in the startup prompt and as `/skill:probe-skill`, and project trust (`defaultProjectTrust`) does not block it. Record anything surprising (trust prompt, the `+path` forms, how a missing or empty directory behaves) in "As built".
2. **Create the layout.** `apps/development/skills/` holds one directory per Skill, `apps/development/skills/<name>/SKILL.md`, with optional supporting files beside it. Add `apps/development/skills/.gitkeep` so the directory exists before Task 5 adds Skills. Frontmatter is the portable pair, `name` (equal to the directory name, lowercase letters, digits and single hyphens, at most 64 characters) and `description` (what it does and when to use it, at most 1024 characters).
3. **Add `.pi/settings.json`**, the one file that names the dependency on pi's discovery:
   ```json
   { "skills": ["../apps/development/skills"] }
   ```
   Nothing else in the repository (no symlink under `.pi/skills/` or `.agents/skills/`, no copy, no extension) refers to pi's lookup rules. Check `.gitignore` does not exclude `.pi/settings.json`.
4. **Add a layout test** in `apps/development/tests/` (`test_skill_layout.py`) that walks `apps/development/skills/*/`, and for every directory asserts a `SKILL.md` exists, its frontmatter parses, `name` equals the directory name and matches the naming rule, and `description` is present and within the length limit. It also asserts `.pi/settings.json` parses and that each `skills` path resolves from `.pi/` to an existing directory. With no Skills yet it passes vacuously; the test is what keeps Tasks 5–10 honest. A second case runs the checker against a temporary bad Skill (wrong name, no description) to prove it fails. Frontmatter is parsed with PyYAML if it is already a dependency of `apps/development`, otherwise with a small parser in the test; no new dependency.
5. **Prove loading.** Add a throwaway Skill under `apps/development/skills/` (not committed), start a fresh pi session in the worktree (`pi -p` with a prompt that asks it to list its available Skills, or an interactive session if print mode cannot show them), and confirm the Skill is listed with its description and path. Then delete the Skill and confirm the session lists no repository Skill. Repeat once from a subdirectory (`apps/development/`) to confirm the project settings are found from below the root. Paste the commands and the observed listing into "As built". Because the real Skills arrive in Task 5, this is the only way to prove loading now; Task 5's PR repeats the one-line check against a real Skill.
6. **Document it** in `README.md`: one short section ("Skills") saying Skills live in `apps/development/skills/<name>/SKILL.md`, that pi loads them through `.pi/settings.json`, and how to check (`/reload` after editing, `platform/check`). It does not describe any Skill's content, and the layout rules are stated only there, not in `AGENTS.md`. `AGENTS.md` gets one routing line to the README section in its Layout block (the `apps/development/skills/` entry).
7. Run `platform/check` (with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset, as earlier Tasks found) and confirm CI's `gate` is green.

**Testing.** The layout test (good tree passes; bad Skill fails), a JSON parse of `.pi/settings.json`, the manual fresh-session listing from step 5 recorded in the design doc, and `platform/check`. The listing cannot be an automated test because it needs a model session; the layout test covers everything the repository controls.

### Design

**Decision: one project settings file, pointing at the Skill directory.** Pi offers three ways to find repository Skills: a `skills` path in `.pi/settings.json`, `.agents/skills/` (discovered from the working directory up to the repository root), and a package. Only the first keeps the Skills where decisions §3 and the roadmap put them, `apps/development/`, with no second copy or link, and keeps the dependency on pi in a single reviewable file, which is the roadmap's stated risk mitigation for pi being 0.x. A symlink from `.agents/skills/` would work today but would be a second place that encodes pi's lookup rule, and a symlink in a worktree-per-Task setup adds a failure mode. A package would add an install step for no gain.

**Why a directory per Skill.** The `SKILL.md`-in-a-directory form is the portable one pi recommends, allows supporting files (templates, scripts) beside the Skill, and is the shape Core's Session profile can load later. Core will read the same `apps/development/skills/` path when it builds a Session's Skill set (decisions §3, platform architecture §24 "Sessions load no Skills"); that change belongs to Task 11 and the Development app project, not here. This Task fixes only the path and the file format, so each later Skill is written once.

**Settings path and scope.** Resource paths in project settings resolve from `.pi/`, so the entry is relative (`../apps/development/skills`) and works in every worktree and for Development Sessions, which run in a worktree of this repository. Pi combines project and user lists, so the owner's user-level superpowers package keeps loading until Task 13; name collisions keep the first discovered Skill with a warning, so Task 5–10 Skill names must not collide with superpowers names while both exist. That is a naming check for those Tasks, and the layout test cannot see user settings, so it is not automated. Restricting a Session to exactly Development's Skills stays out of scope (Core completion).

**Naming and the layout test.** The rules the test enforces are pi's own (name equals directory, lowercase-hyphen, length limits), so a Skill that would be silently not loaded ("malformed files and declared skills without descriptions are not loaded") fails `platform/check` and CI instead. The test states no rule about Skill content; process and standards remain in the Skills themselves.

**Empty directory.** `.gitkeep` rather than a placeholder Skill: a placeholder would be a Skill the model could pick and would have to be removed in Task 5. The cost is that the committed state lists no Skill, so the live proof uses an uncommitted throwaway.

**Out of scope.** Any Skill's content (Tasks 5–10), Core's Session profile (Task 11), removing superpowers (Task 13), `apps/shared/` platform Skills, and the legacy `.claude/skills/` domain Skills, which Claude Code finds on its own and the migration project moves.

### As built

Built as planned: `.pi/settings.json` (`{ "skills": ["../apps/development/skills"] }`), `apps/development/skills/.gitkeep`, `apps/development/tests/test_skill_layout.py` (PyYAML, already a dependency via Core), a README "Skills" section and one routing line in `AGENTS.md`. `.gitignore` does not exclude `.pi/`.

**Findings from the probe (pi 1.6.0), which differ from the plan:**

- **Project trust blocks it in print mode.** `.pi/settings.json` is a trust-protected resource and `defaultProjectTrust` is `ask`, so plain `pi -p` silently loaded no repository Skill. `pi -a -p` (`--approve`) trusts the project for the run and the Skill loaded. Interactive sessions get the trust prompt. Core's later Session profile must therefore approve the project (or set trust) when it launches pi.
- **Settings are not found from a subdirectory.** Project configuration is read from `.pi` under the working directory only; a session started in `apps/development/` listed no repository Skill even with `--approve`. The plan's expectation that it is found from below the root was wrong. Sessions (owner's, and Development Sessions in a worktree) must start at the worktree root; the README says so.

**Observed listings** (prompt: list every available skill whose path is inside a repository `apps/` directory as `name | path`, or `NONE`), with an uncommitted throwaway `apps/development/skills/probe-skill/SKILL.md`:

```
$ pi -a -p "<prompt>"                      # repo root, probe present
probe-skill | /home/rob/.local/share/robot/worktrees/489/apps/development/skills/probe-skill/SKILL.md
$ (cd apps/development && pi -a -p "<prompt>")   # subdirectory
NONE
$ pi -a -p "<prompt>"                      # root, probe deleted
NONE
```

Without `-a` at the root, the probe was also not listed (`NONE`). Not probed: the `+path` forms and a missing directory.

## Task 5: Standards Skills

### Plan

1. **Check names first.** List the owner's user-level pi Skills (superpowers) and confirm none is called `code-standards`, `document-standards`, `judgement` or `visual-design`, since a collision keeps only the first and warns (Task 4 design).
2. **Write four Skills**, each `apps/development/skills/<name>/SKILL.md`, in this order, each kept to about one screen:
   - `judgement`: applying [specification §6](../../../context/development/specification.md) when a decision arises in a Step.
   - `code-standards`: applying the Code and Changes parts of §7 while writing or reviewing code.
   - `document-standards`: applying "Documents and comments" and "Agent files are light" of §7 while writing or editing a document, comment or docstring.
   - `visual-design`: applying "Visual first" of §7 to a design, a plan or a change description.
3. **Each Skill has the same shape**: frontmatter (`name`, a `description` saying what it does and when to load it), a first line linking the section of the specification it applies, then only the *procedure* the specification lacks: when to load it, the order of checks, how to find what to check, and what to report. No standard is restated; it is named by the section heading and the reader follows the link.
4. **Content of each**, all procedure:
   - `judgement`: the question order of §6's flowchart is *not* repeated. The Skill gives the practical steps: state the decision and its scope in one sentence before choosing; where departing from the Task design, write the departure and reason where the change description will pick it up; how to write a flag (found / why it matters / suggested next, one flag per finding) and a stop (exactly what is needed, and what has been done so far); the rename-versus-notice test in practice (search every use before deciding).
   - `code-standards`: load before writing code and again before handing on; run the tools first (`platform/check`, named by `README.md`, not copied); then read the diff once per §7 Code heading and report each finding by that heading; for "One name per concept", grep the specification and the code for each new name; for tests, write the failing test first (details in the test-driven-development Skill, Task 6, referenced by name only once it exists). A line for the Changes part: the pull request description is made with the pull-request Skill (Task 8).
   - `document-standards`: load for any `.md`, docstring or comment; before adding a document, search for its home (the "one home per fact" check: `rg` the key terms); choose altitude; rewrite change-language ("now", "no longer", "was") into current-state language; trim comments to what-it-is or why-unusual; for `AGENTS.md` and READMEs, route and do not explain.
   - `visual-design`: choose the diagram kind by what is shown (structure, flow, state, sequence; mockup for anything the owner sees); prefer Mermaid in Markdown as the repository already uses it (specification §6 does); for a visible change, take before and after (Task 12 supplies the Playwright harness; until then screenshots by hand); write the prose only for the reasoning the visual cannot carry.
5. **Cross-references.** Skills link to one another by name (`code-standards` → `judgement` for out-of-scope findings), never by copying. Where a named Skill does not exist yet (Tasks 6–8), the reference is deferred to that Task rather than written now, so no Skill points at a missing one.
6. **Extend the layout test** in `apps/development/tests/test_skill_layout.py` with one case: every relative Markdown link in a `SKILL.md` resolves to an existing file, and every `../` link into `context/` names a heading that exists in its target. This keeps references from rotting when the specification is edited. Add a case with a bad link to prove it fails.
7. **Prove loading.** From the worktree root, `pi -a -p` with the Task 4 listing prompt must list all four Skills with their descriptions (record the output in "As built"). Then give a fresh session a small bait, for example a code snippet with a swallowed exception and a default for a missing input, and confirm `code-standards` is chosen and its findings follow §7 headings (one manual try per Skill, recorded; they are not automated).
8. **No-duplication check.** For each Skill, compare against §6 and §7 and confirm no bullet's wording is reproduced (`rg` for distinctive phrases such as "look-before-you-leap" and "Altitude" in `apps/development/skills/` must return nothing). Run `platform/check` with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset; confirm CI's `gate` is green.

**Testing.** The layout test (names, frontmatter, links and anchors, with bad cases); the fresh-session listing; the manual bait tries; the phrase search for duplication; `platform/check`.

### Design

**Decision: four Skills, one per standard, not one "standards" Skill.** Specification §8 names them as separate discipline Skills, and implementation decisions §1 rejects one large document loaded whole. Each has a distinct trigger (writing code, writing a document, facing a decision, drawing), so a Session loads only what applies. The cost is four descriptions competing for attention; the descriptions state the trigger precisely to keep that cheap.

**Decision: a Skill states procedure, the specification states the standard.** The roadmap's done criterion is that no standard is stated in two places. §6 and §7 are the home of the standards (and are also the vocabulary source); a Skill that restated them would drift. So each Skill is the *how to apply* layer: when to load, order of checks, how to find what to check, how to report. It links to the section and says "apply every point under it". The reader's cost is one link to follow, which a model does with a file read. The alternative of repeating the bullets in compact form would make the Skill self-contained but would be a second home, and was rejected.

**Why those procedures.** Standards that a tool cannot enforce are the ones agents skip, so the Skills spend their words there: finding every use of a name, searching for an existing home before writing a document, and turning a noticed problem into a well-formed flag. "Tools first" is honoured by telling the reader to run `platform/check`, which `README.md` defines, so the command is not copied either.

**Decision: judgement, not escalation, is the Skill's subject.** The specification gives the flow; what an unattended agent lacks is the habit of writing the departure and the flag so the Manager can use them. `judgement` therefore also defines the shape of a flag and a stop, which Step prompts and the outcome contract will reference when thinned in Task 11. It does not define outcome JSON, which belongs to the prompts' contract.

**Decision: references to later Skills are deferred.** Test-driven development, review and pull-request Skills arrive in Tasks 6–8. Linking to them now would fail the link test and mislead a session; those Tasks add one line to the relevant standards Skill when they land. This respects "Tasks 5–8 are independent".

**Decision: test links and anchors.** A Skill's only structural dependency on the repository is its links into the specification. The test catches renamed or moved headings, within the repository's rule that whatever a tool can enforce, a tool enforces. It uses the same parser as the Task 4 layout test and adds no dependency. Heading anchors follow GitHub's slug rule (lowercase, punctuation removed, spaces to hyphens).

**Structure.**

```mermaid
flowchart LR
    S[Step Skills, Tasks 9-10] --> C[code-standards]
    S --> D[document-standards]
    S --> V[visual-design]
    S --> J[judgement]
    C -.links.-> SP[specification §6 and §7]
    D -.links.-> SP
    V -.links.-> SP
    J -.links.-> SP
    C --> J
    D --> V
```

**Out of scope.** Rewording §6 or §7; process discipline, review and pull-request Skills (Tasks 6–8); Step Skills (Tasks 9–10); evals for Skill quality (later project; owner review of the PR is the check now); the Playwright harness (Task 12).

### As built

Four Skills (`judgement`, `code-standards`, `document-standards`, `visual-design`), each a short procedure. **Departure from the plan, on owner feedback:** the Skills do not link into `context/`. They hold the standards themselves, so a reader needs nothing else, and the specification now refers to the Skills: §6 keeps the Manager's side and points to `judgement`; §7 is a list of the three standards Skills. `platform-architecture.md` and the roadmap brief refer to the Skills instead of §7. This replaces the plan's "reference, do not copy": the Skills are the one home, and the specification is the referrer. The layout test still checks that any relative link in a Skill resolves. No name collides with the owner's user-level Skills. A fresh `pi -a -p` listing showed all four with their descriptions in the earlier version; descriptions are unchanged in kind. Per-Skill bait tries were not run (unattended); owner review of the PR is the quality check. `code-standards` has one numbered pass per Code heading and is loaded before reviewing as well as writing; `document-standards` extends an existing home where the fact fits; `document-standards` also says to trim a specification, roadmap or design document as code delivers it (owner comment); `types-pyyaml` is a dev dependency so Pyrefly types the `yaml` import.

## Task 6: Process discipline Skills

### Plan

1. **Read the sources.** Read the five superpowers Skills (`test-driven-development`, `systematic-debugging`, `verification-before-completion`, `writing-plans`, `writing-skills`) under the owner's user-level pi package, and the four standards Skills from Task 5 for their shape and the rules they already hold (`code-standards` item 2 states the tests-first rule).
2. **Choose names that do not collide.** Superpowers stays loaded until Task 13, and pi keeps only the first Skill of a name, with a warning. So Development's Skills take these names: `test-first`, `debugging`, `verification`, `design-writing`, `plan-writing`, `skill-writing`. Confirm by listing the user-level Skill names that none matches.
3. **Write `verification` first**, since the other two point at it. Procedure: before saying work is done, fixed, or passing, run the command that proves it and read its whole output and exit code. It carries the rule on running the check:
   - run `platform/check` on its own: never piped to `tail`/`head`/`grep`, never chained with `;`, `&&` or `||`, in any form, and run any other command as a separate call;
   - run it once, and read the full output and the exit code;
   - never rerun it because the output was unclear. If the output must be limited, redirect it to a file in the same call (`platform/check > /tmp/check.log 2>&1`) and read the file with the read tool, in a following call;
   - the reason, in two sentences: a pipe truncates the pytest summary and a chain can replace the exit code, so the session cannot tell whether the check passed and reruns it (Session 947 lost about 85s this way);
   - the same rule for any test command; a narrower command (`platform/check tests`, one pytest file) is allowed for speed while working, but the final claim rests on a full `platform/check`;
   - claims are evidence-bound: "passes" names the command and its result; a review or a change description that reports a result states what was run.
4. **Write `test-first`** (TDD): one cycle, in order: write one failing test for one behaviour, run it and see it fail for the expected reason (not an error in the test), write the least code to pass, run it, then tidy with the tests green. Include how to choose the first test, what to do for a bug (the reproducing test first), and what not to do (code before the test: delete it and start from the test; tests that pin how rather than what). Running tests: "see `verification`", no restatement of the command rule. Drop superpowers' rationalisation tables and long examples.
5. **Write `debugging`**: reproduce first, read the whole error, find the cause before changing anything (trace backward from the symptom; compare with a working case; add evidence at component boundaries), state one hypothesis, change one thing, test it. After three failed fixes stop and question the design, which in an unattended Session is a flag or a stop under `judgement`. The fix begins with a failing test (`test-first`). Test and check commands: "see `verification`".
6. **Write `design-writing` and `plan-writing`**. `design-writing`: requirements brainstorm, options with reasons, then user flows, behaviour changes, high-level interfaces, edge behaviour, out of scope. `plan-writing`: from the design, a plan is steps in order, each small enough to finish and check on its own, each with how it is tested; it names files and interfaces but does not carry full code in every step; it ends with how the whole is verified. Where a plan is written for a Task, it is written to the Task's design document (`### Plan`, with `### Design` for decisions and reasons), and it is visual first (`visual-design`). Rules on its content: no placeholders ("handle errors", "TBD"), names consistent from step to step, a self-review pass against the Task description before finishing. It does not say how a Step is run; the plan Step Skill (Task 9) calls it.
7. **Write `skill-writing`**: for maintaining Development's own Skills. A Skill is procedure, not restated standard; one trigger per Skill; the `description` says what it does and when to load it, not how it works; the layout rules live in `README.md` → Skills and are referenced, not copied; test a Skill by giving a fresh `pi -a -p` session a task that should trigger it and checking that it was chosen and followed; write the failing case first when changing a Skill that is misbehaving. It also says: when a Skill changes, update the Skills that refer to it by name.
8. **Link them up** with one line each, by name only: `code-standards` item 2 → `test-first`; `document-standards` → none; `judgement` → none. Add the pointer to `verification` where `code-standards` item 1 says to run `platform/check`. Superpowers' Skills that Development will not use stay out. Do not link to Skills that do not exist yet (review, pull-request, Step Skills: Tasks 7–10).
9. **Keep the layout test as the gate.** Task 4/5's `test_skill_layout.py` already validates names, frontmatter and links. Add one case: no `SKILL.md` outside `verification` contains a pipe of `platform/check` or a chained form of it (a regex for `platform/check[^\n]*(\||;|&&|\|\|)` in fenced or inline code), so the rule is stated once and cannot be contradicted by an example in another Skill. Include a bad Skill that fails.
10. **Prove it.** From the worktree root, `pi -a -p` with the Task 4 listing prompt lists all six new Skills with descriptions (record in "As built"). Then two manual tries recorded in "As built": a fresh session asked to fix a small seeded bug chooses `test-first` or `debugging` and runs `platform/check` bare; a fresh session asked to confirm a change passes runs it as a single call. Not automated (needs a model session).
11. **Run `platform/check`** with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset, once, bare, and read the exit code and the full output; confirm CI's `gate` is green.

**Testing.** The layout test (names, frontmatter, links, and the new no-piped-check case with a bad example), the listing, the two manual tries, a phrase search that the check-running rule appears only in `verification` (`rg -n "tail|2>&1" apps/development/skills/` hits only there), and `platform/check`.

### Design

**Decision: five Skills, trimmed and rewritten, not copied.** Decisions §2 makes superpowers a starting point, not a dependency. Each upstream Skill is long because it argues against rationalisation with tables and examples. An unattended agent needs the order of work and the stopping conditions, so each new Skill is one screen of procedure. What is kept: the cycle (red, green, tidy), the debugging order (cause before fix, one change at a time, stop after three failures), evidence before claims, and plans with small checkable steps. What is dropped: the persuasion, the interactive parts (asking the user, human-partner phrasing), subagent hand-offs and the "full code in every step" plan format that decisions §2 rejects.

**Decision: new names, not the upstream ones.** `test-driven-development`, `systematic-debugging`, `verification-before-completion`, `writing-plans` and `writing-skills` are loaded from the owner's user-level package until Task 13. A same-named Skill would be dropped with a warning, silently keeping the upstream one in owner sessions, which is the opposite of the goal. The new names are `test-first`, `debugging`, `verification`, `design-writing`, `plan-writing` and `skill-writing`. They are the names Step Skills will call. If Task 13 later wants the longer names, it is a rename of every use, which the standards say is fine.

**Decision: the check-running rule lives in `verification` alone.** The rule is a fact about one command and how a session reads its result, so it has one home (project rule: no duplication). `test-first` and `debugging` run tests all the time and are the likeliest places for a piped or chained run, so each says "see `verification`" at the point where it says to run tests, and nothing more. `code-standards` item 1 gets the same pointer. A test over the Skill text keeps examples elsewhere from contradicting the rule: a tool enforces what it can.

**Why the rule is shaped this way.** The failure in Session 947 was not the grep; it was that the session could not tell whether the check had passed, so the 85s check ran twice. Two mechanisms caused it: a pipe takes the last lines of the output, which for pytest means no summary, and a `;` chain returns the last command's exit code, here the grep's 1. The rule therefore removes both (no pipe, no chain) and removes the consequence (never rerun for clarity). Redirecting to a file is the sanctioned way to limit output because the check's own exit code is preserved, and the full result remains readable in a later call. The redirect is not a chain: it is one command. `set -e` is not what protects the exit code in a chain, so it is not offered as a workaround. A narrower command is allowed for fast feedback while working because it cannot be mistaken for the final proof, which must be a full `platform/check`.

**Decision: tests first is stated once as procedure in `test-first`; `code-standards` keeps its one-line reference.** The standard ("tests specify behaviour, written before the code") is `code-standards` item 2; `test-first` is how to do the cycle. It names `code-standards` and does not restate the standard, in the same split Task 5 made between standard and procedure. Where the two overlap on the "see it fail" step, `test-first` is the one that carries the detail and item 2 points to it.

**Decision: `plan-writing` writes into the design document, and does not run a Step.** It is the how-to for a plan's content. Where plans live (`docs/projects/<slug>/design.md`, with heading rules) belongs to the plan Step Skill (Task 9) and the Project's own prompts, so `plan-writing` names the section shape only as an example of where a plan goes. Superpowers' writing-plans saves to `docs/superpowers/plans/`, which Task 2 removed; that path does not appear. Visual first applies: a plan that includes structure carries a diagram, via `visual-design`.

**Decision: `skill-writing` is for Development's Skills only.** Its checks are those the repository can verify: layout test, link test, a loading listing, and a fresh-session try. It adds no rules about layout; they are in `README.md`. It states that a Skill's `description` is the trigger and must not summarise the procedure, because a model that reads a summary may follow it instead of loading the Skill (an upstream finding worth keeping).

**Decision: no tool-specific commands beyond `platform/check` and pi.** The Skills say "the check" in the sense of `README.md` and name `platform/check` where the rule needs the exact command. Nothing names `pytest` flags except as an example of a narrower run.

**Structure.**

```mermaid
flowchart LR
    S[Step Skills, Tasks 9-10] --> T[test-first]
    S --> D[debugging]
    S --> G[design-writing]
    S --> P[plan-writing]
    G -->|design feeds| P
    S --> V[verification]
    S --> K[skill-writing]
    T -->|running tests| V
    D -->|running tests| V
    D -->|fix starts with a failing test| T
    C[code-standards] --> T
    C -->|run the tools| V
    P --> VD[visual-design]
```

**Out of scope.** Review and receiving-review Skills (Task 7), the pull-request Skill (Task 8), the Step Skills that call these (Tasks 9–10), removing superpowers (Task 13), brainstorming/`project-design` (a later Task), and evals of Skill quality. Changing `platform/check` itself (for example a quiet mode) is not needed: the redirect-to-file route covers limited output.

### As built

Built as planned, with design split from plan on owner feedback: `verification`, `test-first`, `debugging`, `design-writing`, `plan-writing` and `skill-writing` under `apps/development/skills/`, none colliding with a user-level name. `code-standards` items 1 and 2 point at `verification` and `test-first` by name.

- The layout test gained `check_rule_problems`: no `SKILL.md` outside `verification` may show `platform/check` piped or chained inside inline code or on a fenced line (with a bad-example test). The planned regex over the whole line also matched prose in `code-standards`, so it is limited to code spans and lines that start with the command.
- `pi -a -p` with the listing prompt, run from the worktree root, listed the five Skills then built (before the design split; `design-writing` follows the same layout and is covered by the layout test) with their descriptions next to the three standards Skills and `visual-design`.
- Owner feedback: design and plan are separate Skills. `design-writing` brainstorms requirements and why, weighs options, then sketches the state after implementation and how it differs from now (UI, key interfaces as before/after code snippets, architecture, edge behaviour), enough for the reader to know what to expect and steer; setup, ordering, coding details, testing and validation are left to the plan. `plan-writing` takes the finished design and covers implementation only: ordered, tested steps. Project-level design (brainstorming/`project-design`) stays a later Task.
- The two manual tries with a fresh model session (seeded bug; confirm a change passes) were not run: the session was unattended and the check takes about 90s. They remain for the owner.

## Task 7: Review Skills

### Plan

1. **Read the sources.** Read the user-level `requesting-code-review` and `receiving-code-review` Skills, the current `apps/development/development/prompts/validate.md` (it holds the review rules in use today: owner direction is part of the spec, owner beats plan, verdict and must-fix findings), [specification §5](../../../context/development/specification.md) and the existing discipline Skills for shape (`judgement`, `code-standards`, `verification`).
2. **Names.** `giving-review` and `receiving-review`. Neither collides with the upstream `requesting-code-review` or `receiving-code-review` (still loaded until Task 13); confirm by listing the user-level Skill names.
3. **Write `giving-review`** (`apps/development/skills/giving-review/SKILL.md`), the core of `validate`. Procedure, in order:
   1. Gather the inputs: the Task's design section (`### Plan`, `### Design`), the diff, and the owner's `feedback` and `comments`, if any.
   2. Treat the owner's direction as part of the spec. A change the owner asked for that the plan omits is correct: check it was made, does what was said, has a test where one is expected, and that the design section records it. A missing or unrecorded request is a finding. Never ask for an owner-requested change to be removed, reverted or weakened; if the request looks wrong, say so in the summary and still pass. Where the owner's direction and the plan conflict, the owner wins and the summary says so plainly (not a finding).
   3. Run the check once, as `verification` says, and read the result. A failing check is a failing verdict.
   4. Read the diff against the design: the plan was followed; each departure is stated in the design section with its reason (`judgement`); the design section is current; nothing unrelated slipped in.
   5. Apply the standards by name, not by copy: `code-standards` for code and tests, `document-standards` for documents, `visual-design` for design sections and change descriptions. A cleanup Task has no design section; its checks are that the project directory is deleted, lasting content has moved, and the check passes.
   6. Sort every observation: a **finding** (must fix before merge: names the file and line, what is wrong, and what would make it right), a **flag** (beyond this Task: `judgement`'s three parts), or nothing (style preference: left out).
   7. Give the verdict: `pass` or `fail`. `fail` only with at least one finding; `pass` has none. The summary says what was run and what was read, and states any owner-versus-plan conflict.
   8. Read-only: never commit, push or comment on the pull request.
4. **Write `receiving-review`** (`apps/development/skills/receiving-review/SKILL.md`), how `execute` answers findings, owner comments and failing checks. Procedure:
   1. Collect every item: validate findings, owner comments on the pull request, owner `feedback`, failing checks. List them before changing anything.
   2. Read each fully and restate it in one line. If an item is unclear, decide the likeliest reading within scope, write the reading down, and flag it (`judgement`); stop only if no reading lets the Step finish.
   3. Check each item against the code before acting (`rg` for the claim). Classify: right, then fix; already true, then answer with where; wrong or out of scope, then answer with a reason, or flag if beyond the Task. An owner's request is checked like any item (an owner can be wrong): if right, do it and record it in the design section if it changes the plan; if wrong, push back with evidence, do it anyway when harmless and reversible and record the objection, and stop with `needs_input` when doing it would break something.
   4. Fix one item at a time, in order: blocking, simple, then complex. Each behaviour fix starts with a failing test (`test-first`); run the check after the set, as `verification` says.
   5. Answer every item, in the pull request description or the comment thread as the pull-request Skill (Task 8) will say, until then in the change's summary: what changed, or why not. No performative agreement ("you're absolutely right"); state the fix or the reason.
   6. Do not mark an item addressed without evidence: the commit or the line, and the result of the check.
5. **Cross-references.** Add one line by name: `code-standards` pass list points to `giving-review` where it says "When reviewing". `giving-review` and `receiving-review` name each other only where a handoff happens (findings, then receiving). No reference to Step Skills or the pull-request Skill (Tasks 8–9).
6. **Layout test.** The existing `apps/development/tests/test_skill_layout.py` covers names, frontmatter, links and the check-rule. No new case is needed beyond confirming both Skills pass it.
7. **Prove it.** From the worktree root `pi -a -p` with the listing prompt lists both Skills with descriptions (record in "As built"). Then, where a model session is available, give a fresh session a small diff seeded with one real defect and an owner-requested extra change: confirm it fails the diff on the defect only and passes the extra change. Give another session a findings list with one wrong item: confirm it answers the wrong item with a reason. Record both; they are manual.
8. **No-duplication check.** `rg` for distinctive phrases of `code-standards` and the validate prompt in the two new Skills; the owner-direction rules must have one home, `giving-review` (Task 11 removes them from the prompt). Run `platform/check` bare with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset; confirm CI's `gate` is green.

**Testing.** The layout test; the listing; two manual tries; phrase search; `platform/check`.

### Design

**Decision: two Skills, one per side of a review.** The roles differ (the reviewer is read-only and independent; the receiver changes code and must answer), they run in different Steps (`validate`, `execute`) and their triggers are distinct. Specification §8 lists giving and receiving review as separate discipline Skills.

**Decision: `giving-review` is the validate procedure, not the Step.** The Step Skill `validate` (Task 9) will say how a Step runs (inputs, outcome shape, what the Manager does with the verdict) and call `giving-review` for how to review. This lets the owner's pi sessions review a change by the same procedure, and Project validate (Task 10) reuse it against the Project design. `giving-review` is therefore written against "the design" and "the change", not against Core's Step names or outcome JSON.

**Decision: the owner-direction rules move here from the prompt.** They are review procedure, today held only in `validate.md`, and are the lessons of earlier reviews (a reviewer reporting an owner's request as unplanned). They have one home. The prompt keeps them until Task 11 thins it; between now and then there are two copies, a known and short-lived exception noted for Task 11, as Task 5 noted for the specification.

**Decision: finding, flag, or nothing.** The existing prompt says "fail only for must-fix; leave out style". §5 says the Manager decides what findings lead to. A reviewer that blurs must-fix with suggestion makes the Manager loop `execute` on taste. So the Skill makes the sort explicit, and sends out-of-scope observations to `judgement` flags, which already have a shape.

**Decision: standards are applied by name.** The reviewer loads `code-standards` and others and reports findings under their headings. Nothing of those standards is restated (one home per fact).

**Decision: `receiving-review` drops superpowers' interactive parts.** Upstream's "ask your human partner" and its social rules suit an attended chat. Unattended, the equivalents are: write the reading and flag, or stop only if blocked. Pushing back is kept, as evidence in the summary (next decision). Kept: verify before implementing, one item at a time, no performative agreement, answer every item. Dropped: signals, gratitude rules and GitHub reply mechanics, which are the pull-request Skill's (Task 8).

**Decision: owner requests are checked, and pushed back on with evidence.** An owner can be wrong, so the receiver checks an owner's request like any item. If it agrees, it does it and records it if the plan changes. If it disagrees, it states the objection with evidence in the summary as a discussion opener; a harmless, reversible request is still done as asked, with the objection recorded; if doing it would break something, it stops with `needs_input` and a question setting out the options. `giving-review` differs: the reviewer says so in the summary and still passes, since the owner owns the review (§5). (Supersedes the earlier decision "owner requests are not argued with", revised after owner comment on PR #41.)

**Structure.**

```mermaid
flowchart LR
    V[validate Step Skill, Task 9] --> G[giving-review]
    E[execute Step Skill, Task 9] --> R[receiving-review]
    G -->|findings| R
    G --> C[code-standards]
    G --> DS[document-standards]
    G --> VD[visual-design]
    G --> VR[verification]
    G --> J[judgement]
    R --> T[test-first]
    R --> VR
    R --> J
```

**Out of scope.** The pull-request Skill and how comments are answered on GitHub (Task 8); Step Skills (Tasks 9–10); thinning `validate.md` (Task 11); a code-review subagent hand-off (Core runs Steps, decisions §2); evals of review quality (later project); removing superpowers (Task 13).

### As built

Built as planned: `giving-review` and `receiving-review` under `apps/development/skills/`, neither colliding with the user-level `requesting-code-review` or `receiving-code-review`. `code-standards` now points to `giving-review` where it says "When reviewing"; `giving-review` names `receiving-review` at the findings handoff, and `receiving-review` names `giving-review` as the source of findings. Neither names Step Skills or the pull-request Skill; `receiving-review` says answers go in the change's summary until Task 8.

- `pi -a -p` with the listing prompt, run from the worktree root, listed both Skills with their descriptions among the other repository Skills.
- No-duplication: the owner-direction rules are in `giving-review` only in the Skills; `validate.md` keeps its copy until Task 11 thins it, as planned.
- The two manual tries with a fresh model session (seeded defect plus owner-requested change; findings list with one wrong item) were not run: the session was unattended. They remain for the owner.
- Revised after owner comment on PR #41 ("an owner can be wrong; push back and open a discussion"). This supersedes the decision "owner requests are not argued with" for `receiving-review`: an owner's request is checked like any item; on disagreement the receiver states the objection with evidence, does a harmless reversible request as asked and records the objection, and stops with `needs_input` when doing it would break something. `giving-review` is unchanged: the reviewer says so in the summary and still passes.

## Task 8: Pull-request management Skill

### Plan

1. **Read the sources.** The yolo `git-create-pr`, `git-address-pr-issues`, `git-monitor-pr`, `git-babysit`, `git-commit`, `git-push` and `git-ship` Skills (from the owner's checkout; the execute Step lists which it could read and says so if any is unavailable), [implementation decisions §2 and §4](../../../context/development/implementation-decisions.md), [specification §7](../../../context/development/specification.md) (`code-standards` covers "the pull request that delivers a change"), `receiving-review` (it defers GitHub answers to this Skill) and the existing Skills for shape. Run `gh pr --help` and `gh api` calls on a scratch branch to confirm the commands used.
2. **Name.** `pull-request`. Confirm no collision with a user-level Skill name.
3. **Write `apps/development/skills/pull-request/SKILL.md`.** One trigger: managing a pull request through its life. Sections, in order:
   1. **Commit and push.** Small commits with a message saying why; stage named files, not `git add -A`; never `--no-verify`, never force-push except `--force-with-lease` after a rebase of one's own branch; never push to the base branch. Run the check before the push, as `verification` says.
   2. **Create.** `gh pr create --base <base> --head <branch>`, the base being the Task's base branch (the previous Task's branch when stacked). Title is the Task title; body follows `code-standards`' pull-request rules (referred to, not copied) and links the design section. A UI change adds the before-and-after screenshots (placeholder line for Task 12 to fill in).
   3. **Update.** Push to the same branch; edit the body with `gh pr edit` when the change's scope moved. The description stays true of the current diff.
   4. **Read checks.** `gh pr checks`; for a failure, read the log (`gh run view --log-failed`) and reproduce locally with `platform/check` before fixing. Wait for pending checks with a bounded poll (`gh pr checks --watch` with a timeout), and never report green on pending.
   5. **Read feedback.** Three sources, all read: reviews, inline review comments, and issue comments (`gh pr view --json reviews,comments`, `gh api repos/{owner}/{repo}/pulls/{n}/comments`). Skip comments that carry `<!-- robot-agent -->` (our own) and ones already answered. Hand the items to `receiving-review`.
   6. **Respond.** Every piece of feedback gets a response on GitHub, in the place it was left: a reply in the thread for an inline review comment, a pull-request comment for a review body or issue comment. Each response names the commit that addressed it, or says why nothing changed (evidence, per `receiving-review`). Every response we post carries the marker `<!-- robot-agent -->` on its own line (the Session rules allow a GitHub comment only with the marker, and the owner's standing instruction to answer all feedback makes each one necessary). Reply only after the fix is pushed, so the commit exists. Never post a review, approve or request changes; replies and comments only. The Step summary also lists the items and answers.
   7. **Rebase a stacked branch.** When the base branch moved or its PR merged: `git fetch`, then `git rebase --onto <new-base> <old-base-tip> <branch>` (the old tip is recorded before the fetch, or found with `git merge-base`), resolve conflicts by intent (read both sides; never take one wholesale), re-run the check, `git push --force-with-lease`, then `gh pr edit --base <new-base>` if the base changed. Rebase upward one branch at a time. Do not rebase a branch someone else has pushed to.
   8. **Never.** Merge or close a pull request, approve one, or mark it ready on the owner's behalf. Merging is the owner's (specification §5).
4. **Cross-references.** `receiving-review` step 5 now says "in the pull request as `pull-request` says" instead of "in the change's summary until Task 8"; `code-standards` is named for pull-request content. `pull-request` names `receiving-review` at the feedback handoff and `verification` before push. No reference to Step Skills (Task 9).
5. **Layout test.** `apps/development/tests/test_skill_layout.py` must pass for the new Skill; no new case unless a rule is added.
6. **Prove it.** From the worktree root `pi -a -p` with the listing prompt lists `pull-request` with its description. On a scratch repository (a local bare remote, so no real GitHub is touched), run the rebase recipe on a two-branch stack after the lower branch gains a commit, and confirm the result and the `--force-with-lease` push. The `gh` commands cannot run against a bare remote, so they are checked against `gh` help output and the real PR for this Task; any not exercised is recorded in "As built".
7. **No-duplication check.** `rg` shows the pull-request content rules only in `code-standards`, the owner-and-comment rules only in `receiving-review`, the marker rule only referred to. Run `platform/check` bare with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset.

**Testing.** The layout test; the listing; the scratch-repo rebase; phrase search; `platform/check`.

### Design

**Decision: one Skill, `pull-request`, for the whole life.** Creating, updating, reading checks and feedback, responding and rebasing share the same tools, state and prohibitions, and a Session meets them in sequence on one pull request. Splitting as yolo does (create, address, monitor, babysit, ship) gives seven triggers the model must choose among. Yolo's `git-ship` and `git-babysit` loops are dropped: Core's Manager owns when a Step re-runs and when to merge (decisions §2, which assigns pull requests and merges to Core and Development).

**Decision: procedure, not Step.** Like `giving-review`, it is written against "the pull request" and "the branch", not Core's Step names or outcome JSON, so the owner's pi sessions use it too. The Step Skills (Task 9) name it.

**Decision: every feedback item is answered on GitHub, with the marker.** On owner feedback: the owner can review any pull request, and all feedback must be answered. The Session rules forbid GitHub comments except where unavoidable, and carrying the marker; answering the owner's feedback is that case, so the Skill makes replies the normal response, not an exception. Replies go in the thread (inline) or as a pull-request comment (review body, issue comment), after the fix is pushed so each can cite its commit. The marker lets feedback reading skip our own replies, so it never answers itself. Reviews, approvals and change requests stay forbidden: a reply is not a verdict. This replaces the earlier draft, which put answers in the description.

**Decision: never merge, close or approve.** That is the owner's act (specification §5). Stating it as the last section keeps it from being lost among mechanics.

**Decision: rebase with `--onto`.** A stack's lower PR is often squash-merged, so a plain rebase replays the lower branch's already-merged commits and conflicts. `--onto <new-base> <old-base-tip>` moves only this branch's own commits. `--force-with-lease`, not `--force`, so a rebase never overwrites a push it has not seen.

**Decision: the check before push, and failures reproduced locally.** CI's `gate` runs `platform/check` (Task 3), so reproducing a failure locally is exact and cheaper than reading logs alone. Not reporting green on pending checks follows `verification`.

**Decision: standards by reference.** What a pull-request description must contain is `code-standards`' (specification §7); the Skill only says where to put it and how to update it. How to judge and answer feedback is `receiving-review`'s. Nothing is stated twice.

**Decision: the visual record is a stub here.** Task 12 adds the before-and-after pattern once the Playwright harness exists; this Skill leaves a single marked line for it, so Task 12 edits one place.

**Structure.**

```mermaid
flowchart LR
    P[pull-request] --> V[verification]
    P --> C[code-standards]
    P -->|feedback items| R[receiving-review]
    P --> G[gh and git]
    S[Step Skills, Task 9] --> P
```

**Out of scope.** Step Skills (Tasks 9–10); the screenshot convention (Task 12); Core's own pull-request handling and merge (Development app project); CI changes (Task 3 is done); the shipping and babysitting loops.

### As built

`apps/development/skills/pull-request/SKILL.md` written as planned (eight sections); `receiving-review` step 5 now points to it. Yolo `git-*` Skills were not available in this worktree, so the Skill was written from the plan and `gh` knowledge. Verified: layout test, `pi -a -p` listing shows `pull-request`, and the `--onto` rebase with `--force-with-lease` on a scratch bare remote (the stacked branch carried only its own commit atop the moved base). `gh` commands were not exercised except `gh pr create` for this Task's PR; the rest are unrun against GitHub.

Owner review changes: the Skill opens with a rule that all GitHub interaction goes through `gh`, then a line naming `code-standards` and `receiving-review` as Skills to load and when (steps 5 and 8 also say "Skill"); a ninth section ("Get it ready for review", a bounded iterate loop, not a babysit/ship loop) was added before "Never"; and `code-standards`' Changes rule now states what the description contains (screenshots, summary, design link, checks, departures), so the description content stays in one place.

## Task 9: Step Skills for today's layers

### Plan

1. **Read the sources.** The five prompts in `apps/development/development/prompts/` (`plan.md`, `execute.md`, `validate.md`, `cleanup.md`, `project-plan.md`; `common.md` for what stays in the prompt), [specification §§5–8](../../../context/development/specification.md), [implementation decisions §1](../../../context/development/implementation-decisions.md), and the thirteen existing Skills, for shape and so that nothing is restated. List the user-level Skill names and confirm the new names do not collide.
2. **Names.** `task-plan`, `execute`, `validate`, `cleanup`, `project-plan`. (`project-design`, `task-design` and Project validate are Task 10.) Before writing, check which of `execute`, `validate` collide with a user-level Skill; if one does, rename (for example `task-execute`) and say so in "As built".
3. **Write each Skill** as `apps/development/skills/<name>/SKILL.md`, a short ordered procedure. Each says what the Step is for, what it reads, what it does in order, which Skills it loads and when (by name), what it must not do, and what it reports in words. None states the JSON outcome shape, the unattended rules or the Step context; those stay in the prompt until Task 11. Each says "report as the outcome contract in your context says", and names the fields only as "the verdict", "the pull request number" and so on. Content:
   - **`task-plan`**: read the repo, the Project goal, the other Tasks and the design document; for a build Task write `### Plan` (load `plan-writing`: ordered small steps, each with how it is tested) and `### Design` (load `design-writing`: what and why, a sketch, how it differs from today), under the heading the context gives; leave other sections untouched; revise for `feedback`, `qa` and `guidance`; apply `document-standards` and `visual-design`; decide, flag and carry on per `judgement`; change only the design document; commit and push; report the commit and the section text.
   - **`execute`**: the section is the plan, read it first. Collect every item (owner `feedback`, PR `comments`, validation `findings`, a merge error, `guidance`, `qa`) and handle them as `receiving-review` says, including owner-beats-findings. Build with `test-first`, and `debugging` for any failure. Apply `code-standards`. Update the design section to what was built (departures and owner-requested changes under "As built", per `judgement`). Run the check as `verification` says. Commit, push, open or update the pull request and answer feedback as `pull-request` says. Report the pull request number. Never merge or close.
   - **`validate`**: independent and read-only. The procedure is `giving-review`; this Skill adds only what is Step-specific: the inputs come from the context (the section, the pull request diff, `feedback`, `comments`), a cleanup Task is reviewed by the cleanup checks that `giving-review` names, and the verdict and findings are reported in the form the contract gives. Never commit, push or comment.
   - **`cleanup`**: the Project's last Task. Read `docs/projects/<slug>/` and the merged code; move each lasting fact to its one home (rationale in docstrings and tests; concept and architecture changes in the long-lived documents; no duplication, `document-standards`) before deleting the directory; handle the same items as `execute` (by reference to `receiving-review`); run the check; commit, push, open or update the pull request per `pull-request`; report the pull request number.
   - **`project-plan`**: propose, never edit (read-only worktree). Size Tasks to one pull request each, with a title and description that tell a later Session what to build and why (`plan-writing`'s sizing and `document-standards`). Rules for what may be changed: the cleanup Task is untouched and last; only Ready Tasks are edited, moved or abandoned; "no change" is a valid answer and is stated, not omitted. Say what each kind of change is in words (create, edit, move, abandon, revise the Project's title and goal) and defer the op encoding to the outcome contract. The first plan breaks the goal down; an owner steer is followed; `feedback` and `qa` on an earlier proposal are addressed; when the owner asked, the summary answers them directly.
4. **Cross-references.** Each Step Skill names discipline Skills only by name and trigger ("load `verification` before reporting done"). Step Skills do not name one another except where the flow does (`execute` is followed by `validate`; `cleanup` points to `execute`'s item handling by name only). Add the standards' one-line pointers only if a discipline Skill claims to be called "from Step Skills" and now has the wrong name.
5. **No duplication.** `rg` for distinctive phrases of the discipline Skills (owner-direction rules, the pull-request marker and rebase recipe, the finding-flag-nothing sort, the standards lists) in the five new Skills: none should appear. The prompts still hold the old text; Task 11 thins them, a known and short-lived duplicate, as Tasks 5 and 7 noted.
6. **Layout test.** `apps/development/tests/test_skill_layout.py` must pass for all five. Add no case unless a rule is added; if the test checks that cross-references resolve, confirm each Skill name used exists.
7. **Prove it.** From the worktree root, `pi -a -p` with the listing prompt lists all five with their descriptions (record in "As built"). Where a model session is available, run `task-plan` on a trivial scratch Task and `validate` on a small seeded diff and record the result; if not, say so. These are manual.
8. Run `platform/check` bare (`ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset) and confirm CI's `gate` is green.

**Testing.** The layout test; the listing; the phrase search; the manual tries; `platform/check`.

### Design

**Decision: Step Skills are the procedure, and no more.** A Step Skill says what the layer does, in what order, with which discipline Skills at which point, and what it must not do (specification §8; decisions §1). It does not restate a discipline Skill, so each way of working has one home. A Step Skill is short because the substance sits in `plan-writing`, `receiving-review`, `giving-review`, `pull-request` and the rest.

**Decision: the outcome contract and unattended rules stay out.** The JSON shape, the "never ask" rules and the Step context are Core's to supply and are the thin prompt's job (decisions §1, Task 11). Writing them here would make a second copy that drifts, and would make the Skills unusable by the owner in pi, who needs the procedure but has no outcome file. So Step Skills are written for the person doing the work: attended or not. Where the two differ, `judgement` already settles it: decide, record and flag, and stop only when blocked. Skills mention results in words ("report the pull request number") and send the shape to the contract.

**Decision: `validate` is a thin wrapper over `giving-review`.** Task 7 put the review procedure into `giving-review` precisely so Step-specific content here would be small: where inputs come from, and that a cleanup Task uses the cleanup checks. The Skill exists so a Session has one name to load per Step, and so Project validate (Task 10) can be added as a mode without touching `giving-review`.

**Decision: `execute` and `cleanup` share item handling by reference.** Both receive feedback, comments, findings and a merge error. The rule is in `receiving-review`; each Step Skill only says to collect the Step's input items and load it. `cleanup` is separate from `execute` because its goal, inputs and checks differ (no design section, a deletion, a lasting-home decision), and the Manager picks Skills per Step kind.

**Decision: `project-plan` carries the plan-change rules, not the encoding.** Which Tasks may be touched, that cleanup is fixed and last, and that no change is a valid answer are procedure and live in the Skill. How ops are shaped (`after` ids, `new:<i>`, null keys) is the wire format of Core's outcome, in the contract, and changes with Core; the Skill describes the kinds of change and defers the format. If the Development app project later wants the Skill to carry ordering rules, it may revise it.

**Decision: names are the layer names.** `task-plan`, `execute`, `validate`, `cleanup` and `project-plan` match the specification's layers and Step kinds. The roadmap's `task-plan`, `execute` and `validate` are fixed; `cleanup` is added because it is a Step kind in the manifest today (the Task description lists it). Task 10 adds the other layers by the same rule.

**Decision: the prompts are not touched.** The existing prompts keep working until Task 11 wires Skills into Sessions and cuts them. Until then the procedure exists twice: the same short-lived exception as in Tasks 5 and 7, recorded for Task 11, which removes the prompt copy. The Step Skills are written from the prompts, so the cut loses nothing.

**Structure.**

```mermaid
flowchart LR
    TP[task-plan] --> PW[plan-writing]
    TP --> DW[design-writing]
    EX[execute] --> RR[receiving-review]
    EX --> TF[test-first]
    EX --> PR[pull-request]
    VA[validate] --> GR[giving-review]
    CL[cleanup] --> RR
    CL --> PR
    PP[project-plan] --> PW
    ALL[every Step Skill] --> J[judgement]
    ALL --> V[verification]
    ALL --> DS[document-standards]
    EX --> CS[code-standards]
```

**Out of scope.** `project-design`, `task-design` and Project validate (Task 10); thin prompts and loading Skills in Sessions (Task 11, Development app project); Core's manifest and outcome changes; evals of the Skills; removing superpowers (Task 13).

### As built

- Wrote the five Skills in `apps/development/skills/` (`task-plan`, `execute`, `validate`, `cleanup`, `project-plan`) as planned. The only user-level Skill is `machine-setup`, so no name collided and none was renamed.
- Layout test passes unchanged; no case added. `pi -a -p` with the listing prompt lists all five with their descriptions.
- `platform/check` passes. The manual model tries (`task-plan` on a scratch Task, `validate` on a seeded diff) were not run: no unattended model session was available for them.
- Owner review changes: `task-plan` is `task-design-plan` and `project-plan` is `project-design-plan`, so the names and bodies say design as well as plan (the Step Skill names in `context/development/architecture.md` and the roadmap follow; the Plan text above keeps the original names). `execute` reads the accepted design and plan. `cleanup` gained a step that removes leftover Project branches and worktrees (excluding its own PR branch and worktree).
- Second owner review: every Task and Project has a design and an execution plan, design first. `task-design-plan` now writes `### Design` then `### Plan` and calls the plan the execution plan the execute step follows; `execute`, `validate` and `project-design-plan` use the same terms, and `giving-review` lists the section as design, then plan. Each Step Skill opens by saying it is a Step Skill that is loaded first and names disciplines at set points; `skill-writing` defines the two kinds (a Step loads one Step Skill; discipline Skills never name a Step Skill) so agents do not confuse them. Existing sections, including this one, keep their Plan-then-Design order until the design documents are cleaned up (Task 14).

## Task 10: Step Skills for layers not yet in the manifest

### Design

**Decision: three additions, no new discipline.** `project-design` and `task-design` are Step Skills for the two design layers that [specification §3](../../../context/development/specification.md) names and today's manifest lacks. Project validate is a mode of the existing `validate` Skill, so a Session has one name to load for checking ([implementation decisions §1](../../../context/development/implementation-decisions.md)). Each follows the shape Task 9 set: a short ordered procedure, loaded first, naming discipline Skills at the point of use, never restating them, and never stating the outcome JSON or unattended rules (Task 11's thin prompt carries those). Written for whoever does the work, attended in pi or not; `judgement` settles the difference.

**Decision: `project-design` is the basis of brainstorming, cut to the specification.** Per decisions §2 it is visual first and writes a working document. Order:
1. Read the request or the captured design, the repository, `context/` and any existing Project design. A captured design (specification §3) is checked against the repository and standards and completed, not redone.
2. Write the Project design at the altitude of §3: what the Project is for and must do (behaviour, goals, non-goals, anti-goals, constraints), then architecture, main interfaces and key design changes, with the approaches considered. No Task breakdown and no implementation detail; that is the Project plan's job.
3. Record only real choices (options, the one chosen, why); a choice with one obvious answer is not recorded. A visual (diagram or mockup) comes first where the idea is visual: `visual-design`.
4. Questions: ask only what the repository cannot answer and the owner must decide. Attended, ask; unattended, `judgement` applies (decide, record, flag; stop only when blocked, with the question). No question-asking loop of its own, unlike brainstorming.
5. Revise for `feedback`, `qa` and `guidance`; apply `design-writing` and `document-standards`; change only the design document; commit and push as `pull-request` says; report.

**Decision: `task-design` is the design half of `task-design-plan`.** The specification has Task design and Task plan as separate layers with separate gates; today's Skill does both in one Step. `task-design` writes `### Design` only (load `design-writing`: how it is built and why, detailed enough to plan from, departures from existing code or tests said and justified). It stops before the plan, so an owner can accept the design first. It uses the same heading, leaves other sections alone and revises for feedback. To keep one home for the rule, `task-design-plan` is left whole and `task-design` refers to it for the shared mechanics (read, heading, leave others, commit, report) by name rather than copying them; it states only what differs: no `### Plan`. If `task-design-plan` is later split into `task-design` plus a plan-only Skill, that is the Development app project's change.

**Decision: Project validate is a section of `validate`, not a new Skill.** The procedure is still `giving-review`. `validate` gains a short "Project validate" mode, chosen when the context names a Project and no pull request: the question is whether the whole implementation (the merged code on the base branch) meets the accepted Project design, and whether the repository's long-lived documents describe it (specification §3, §5). Inputs: the Project design, the merged diff across the Project's Tasks, the long-lived documents. It remains read-only. Findings are concrete must-fix items, each of which would become a Task. `giving-review` needs a small addition only if its checks assume a single pull request; the plan checks that and edits it minimally, so the review procedure stays in one place.

**Decision: where the Project design lives.** Specification §4 keeps design documents outside the target repository; today they sit in `docs/projects/<slug>/design.md` and the Step's context names the path. The Skills say "the design document the context names" and "the Project design part of it", not a path, so Development's move to artifacts does not invalidate them. In this document the Project design is the part above the Task sections; the Skill says so only as "where the context says".

**Decision: names.** `project-design` and `task-design` match the layer names and the table in architecture §5 (`project-design`, `task-design`). No collision exists with user-level Skills (only `machine-setup`); the plan rechecks.

**Alternatives rejected.**
- *A separate `project-validate` Skill:* the roadmap says a mode of `validate`, and a second name would duplicate the read-only rules.
- *Merging `task-design` into `task-design-plan` with a flag:* the Skill would need a conditional on its input, and the manifest picks Skills per Step kind.
- *Copying brainstorming's interview loop:* it conflicts with Sessions where nobody is present (decisions §2).

**Structure.**

```mermaid
flowchart LR
    PD[project-design] --> DW[design-writing]
    PD --> VD[visual-design]
    TD[task-design] --> DW
    VA[validate: Project mode] --> GR[giving-review]
    ALL[each] --> J[judgement]
    ALL --> DS[document-standards]
    ALL --> PR[pull-request]
```

**Out of scope.** Core and the manifest gaining these Steps and their flags, gates and outcomes (Development app project); thin prompts (Task 11); evals; removing superpowers (Task 13). The Skills may be revised by the Development app project once the Steps run.

### Plan

1. **Read** the specification §§3–5, decisions §§1–2, architecture §5, and `task-design-plan`, `project-design-plan`, `validate`, `giving-review`, `design-writing`, `skill-writing`. List user-level Skill names to confirm no collision.
2. **Write `apps/development/skills/project-design/SKILL.md`** with the ordering above. Frontmatter `name` equals the directory; the description says what it does and when to load it (design a new Project, revise or complete a Project design after feedback). Include the opening line that it is a Step Skill, as Task 9's do. Test: layout test.
3. **Write `apps/development/skills/task-design/SKILL.md`**: design only, stops before the plan, refers to `task-design-plan` for the shared mechanics. Test: layout test.
4. **Extend `validate/SKILL.md`** with a Project validate mode: when it applies, inputs, the question, read-only, findings as must-fix items. Update its description so it also fires on "validate a Project". Read `giving-review` and make a minimal edit only if it assumes a pull request throughout.
5. **Cross-references.** Confirm each Skill name used exists and that discipline Skills do not name Step Skills (the rule in `skill-writing`). Update the Step Skill table in `context/development/architecture.md` §5 or the roadmap only if a name or description there is now wrong; otherwise leave them.
6. **No duplication.** `rg` distinctive phrases of `design-writing`, `judgement`, `pull-request` and `giving-review` in the new text; none should appear. Check the new Skills do not state the outcome JSON or unattended rules.
7. **Prove it.** `pi -a -p` with the listing prompt lists the two new Skills and the revised `validate` description. Where a model session is available, run `project-design` on a small scratch request and `validate` in Project mode on a small merged change, and record the result; if not, say so. These are manual.
8. **Record** an "As built" subsection with departures, the listing result and what was not run.
9. Run `platform/check` bare (`ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset), commit, push and open the pull request as `pull-request` says.

**Testing.** The layout test (`apps/development/tests/test_skill_layout.py`) must pass for both new Skills and the edited one; the listing; the phrase search; the manual tries; `platform/check`.

### As built

Built as planned. `project-design` and `task-design` are new; `validate` gained a "Project validate" section and a wider description. `giving-review` needed no edit. Not run: the `pi -a -p` listing and the model tries of `project-design` and Project validate (no model session in this Step); the layout test and `platform/check` cover the structure.

## Task 11: Thin Step prompts

### Design

**Finding: no Core change is needed, so none lands here.** Architecture §24 says "Sessions load no Skills", but that line is stale. `SessionSpec` already has `skills` and `extensions`, and `run_pi` passes each Skill directory as `--skill` and runs with `--approve`, which is the trust flag Task 4 found print mode needs. Development's `DevelopmentSessions.spec` already fills `skills` from `STEP_SKILLS`, resolved from the app package rather than the worktree (so it works in any target repository). The only gap is the content: `STEP_SKILLS` lists discipline Skills for `review`, `validate` and `execute`, none for the plan Steps, and no Step Skill. This Task therefore changes Development's prompts and its Skill selection only. The small Core Session-profile change the Task description anticipated does not exist; the roadmap's risk about it is closed, and the §24 line is corrected here because this Task is what makes it false.

**Decision: a prompt is four things.** Each of `plan.md`, `project-plan.md`, `execute.md`, `refactor.md`, `validate.md` and `review.md` keeps (1) the unattended rules, which stay in `common.md` once (never ask, `needs_input` carrying the `question`, never merge or close, the `<!-- robot-agent -->` marker, work only in the worktree, the outcome file as the last act and the meaning of the three statuses); (2) a sentence on what the Step's context contains and how to treat its input; (3) a pointer to the outcome contract in the context, naming the fields the Step reports in words only where a rule depends on them; (4) the name of the Step Skill, with "load it first". Nothing else. The result is a few lines per kind.

**Decision: what is cut goes to its existing home, and each cut is checked, not assumed.** Tasks 5 to 10 wrote the Skills from these prompts, so most text is already duplicated; the plan verifies that rather than trusting it. Mapping:

| Prompt text | Home |
|---|---|
| "Avoid interactive Skills" | Dropped: no Skill in `apps/development/skills/` is interactive, and a layout test already holds the Skill set |
| Plan section format, other sections untouched, revise for feedback | `task-design-plan` |
| Plan-change rules (closing Task fixed, only Ready Tasks, "no change", sizing) | `project-design-plan` |
| Op encoding (`create` with `after`, `new:<i>`, null keys, `plan_change.project`, "never omit `plan_change`") | The outcome contract in the context, which already carries the shape. If `render_context` does not state a rule the prompt holds (null keys, `plan_change` required when `done`), it moves into the contract text, not a Skill |
| Execute item handling, owner beats findings | `execute`, `receiving-review` |
| `gh pr create --draft --base`, base from the context | `pull-request` already says it |
| Review your own diff before pushing | `execute`, `giving-review` self-review mode |
| Check command `platform/check` | `verification`, `AGENTS.md` and the README |
| Validate: closing Task has no design section; summary goes into the Note; feedback and comments are the owner's words | `validate`; the second two to `giving-review` and `receiving-review` if absent |
| Review: deep mode, no verdict, lens names and models, `platform/check deep`, proposing pitfall entries | `giving-review` (deep mode) and the context's "Review" section for lenses and models; the pitfall-proposal and `platform/check deep` text moves into `giving-review`'s deep section if it is not there |
| Refactor steps (apply pitfalls, move facts to lasting homes, delete the Project directory, check, PR) | `cleanup` |

Any prompt fact the check finds in no Skill is added to the one Skill that owns it, in the same PR, so the cut loses nothing. This follows no-duplication: Tasks 5 to 9 recorded the prompts as a short-lived second copy and this Task ends it.

**Decision: every Session loads all of Development's Skills; the prompt names the Step Skill.** Today `STEP_SKILLS` is a per-kind list that must mirror what each Skill calls, a second place to keep in step with Skill cross-references (Skills call disciplines by name; a missing one sends the agent nowhere). Skill descriptions are the only text loaded up front, and architecture §5 says a Session loads "exactly Development's Skills", so the table goes and `spec` passes every directory under `SKILLS_DIR` that holds a `SKILL.md`. Which Skill runs a Step is then in one place, the prompt, which is also what the owner reads. Step kinds map to Step Skills: Project plan `project-design-plan`; Task plan `task-design-plan`; execute `execute`; the closing Task's execute `cleanup`; validate `validate`; review `giving-review` (deep mode; there is no separate review Step Skill, and none is added). Extensions stay per kind (`STEP_EXTENSIONS`): the lens subagents are not a Skill concern. Rejected: keeping `STEP_SKILLS` as the Step-to-Skill map (the prompt must name it anyway, so two sources), and a Core-rendered "Step Skill: x" line in the context (a Core change for no gain over a static prompt).

**Why Task 10's Skills are not named by any prompt yet.** `project-design` and `task-design` have no Step in the manifest, so no prompt points to them. They load with the rest and wait for the Development app project to add the Steps.

**Tests.** The prompt-text assertions in `test_context.py` (`test_kind_prompts_carry_their_rules`, `test_common_prompt_has_the_rules`) check exactly the text this Task moves. They are rewritten to the new contract: `common.md` holds the unattended rules; each kind prompt names its Step Skill, which must exist as a Skill directory; and no kind prompt restates the rules (no `gh pr create`, no op encoding), which keeps the duplication from returning. `test_skill_layout.py::test_each_step_kind_names_exactly_its_skills` asserts the table being deleted, and is replaced by one asserting the Session loads every Skill and that each prompt's Step Skill exists. `test_development_steps.py` checks `spec.skills` and the prompt file selection and is updated to match.

**Risks.** A thin prompt depends on the agent loading the Step Skill: nothing in a run proves it did. Mitigation: the first Task after merge is reviewed for it, and the existing evals (`apps/development/evals/validate-*`) run against the thin `validate` prompt before and after, with results recorded in "As built". The other risk is losing a rule in the cut, which the mapping check above addresses; the planned search fixes it by adding to a Skill, never back to a prompt.

**Out of scope.** Core's Session profile (no change needed), adding Steps for the design layers, a review Step Skill, Skill content except to receive text a prompt alone carried, and removing superpowers (Task 13).

### Plan

1. **Read** the six prompts, `render_context` (for what the contract and context already say), `steps.py` (`STEP_SKILLS`, `spec`), the Session profile code in `platform/core/work/sessions/harness/` and the three prompt-related test files. Confirm by running a throwaway Session spec (a test, not committed) that every Skill directory reaches `--skill`.
2. **Cross-check the cut before cutting.** For each prompt sentence, find where a Skill or the context already says it, using the mapping in Design; list the ones with no home. Add each to the one Skill that owns it (small edits to `giving-review`, `validate`, `task-design-plan`, `project-design-plan` or `cleanup`), and move any contract-shape rule the prompt holds into `render_context`'s outcome-contract text with its test. Test: the existing Skill layout tests, plus the new context test for each moved rule.
3. **Write the tests first** (`test-first`): rewrite the prompt assertions as in Design (red against today's prompts), and add the test that a Session's `skills` is every Skill directory.
4. **Thin the prompts.** Cut `common.md` to the unattended rules and outcome ending; cut each kind prompt to context sentence, contract pointer and Step Skill name. Tests go green.
5. **Select Skills for a Session.** Replace `STEP_SKILLS` in `steps.py` with a function that returns every directory in `SKILLS_DIR` holding a `SKILL.md`, in name order; keep `STEP_EXTENSIONS`. Remove the superseded layout test.
6. **Correct the documents.** Edit platform architecture §24 (the "Sessions on the host" line says no skills; the "Development short of its architecture" line says prompts carry the whole procedure and Sessions load no Skills) to state what runs: Sessions load Development's Skills and prompts are thin. Check `context/development/architecture.md` §4 to §5 and the README "Skills" section for statements the change makes untrue. Record the roadmap risk as closed.
7. **Prove it.** Run `platform/check` bare (`ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset). Run the `validate-*` evals against the thin prompt where the eval runner can run, and compare with the earlier results; start a real Session on a scratch Project if available and confirm from its events that it loaded its Step Skill. Record both, or say that no model session was available, in "As built".
8. Commit, push, open a draft pull request as `pull-request` says, and confirm CI's `gate` is green.

**Testing.** Rewritten prompt and context tests (red then green); the Session-loads-all-Skills test; the existing Skill layout tests; `platform/check`; the evals and the Session check in step 7, which are manual and recorded.

### As built

- Prompts, `session_skills()` (replacing `STEP_SKILLS`) and tests are as designed. The prompts were already part-thinned by Tasks 5 to 9; each is now a frame sentence, the context contents and the Step Skill's name.
- The cross-check found four texts in no home, now added: the plan-change encoding rules (`never omit plan_change`, `"no change"` is `{"ops": []}`, edits carry both keys) in the outcome contract in `context.py`; deep mode (`platform/check deep`, pitfall proposals and removals) in `giving-review`; "the summary goes into the Note" in `validate`; applying the review's pitfalls in `cleanup`. "Avoid interactive Skills" is dropped as designed.
- Architecture §24 is corrected in both places. I left `docs/roadmap/` alone: those statements are the owner's planning record, and Task 14 cleans design documents.
- Not done: the `validate-*` evals and a real Session on a scratch Project need a model session, which was unavailable here, so the Step Skill loading is unproven until the first Task after merge. `test_agents.py::test_the_pinned_extensions_are_installed` and four e2e tests fail on main too (extensions not installed here); no other check failure.

## Task 12: Playwright visual record

### Design

**Decision: the harness lives in `platform/ui`.** It tests that UI, shares its `package.json`, lockfile, Vite server and TypeScript config, and the PWA project's Task 1 extends it there. A root-level harness would need its own Node project and a way to start the UI. The roadmap proposed this and asked the owner to confirm; no answer was recorded, so this is the working decision (flagged in the Step summary). Moving it later is a directory move.

**Decision: a fixture app, not Core.** The test starts `vite` (Playwright's `webServer`) and answers `/api/*` with `page.route` fixtures, and the WebSocket is left unconnected. It needs no Core, database or Python, so it runs in any worktree and gives the same pixels each time. The PWA project adds richer fixture apps; this Task supplies one.

**Decision: before and after come from the same spec.** The spec takes screenshots of the Inbox and Projects pages, and a run is labelled by `VISUAL_LABEL` (`before` or `after`, default `after`). A Session captures `before` on the unchanged base (in a `git worktree` of the base, or before the first edit), makes its change, then captures `after`. Same spec and fixtures, so a difference is the change.

**Decision: record is not part of `platform/check`.** `npm run check` stays as it is. The visual record is a Session tool, not a gate, and needs a downloaded browser, which would slow and destabilise CI. The PWA project's Task 1 decides the wiring. `vitest` is told to ignore the Playwright spec directory so the two runners do not collide.

**Decision: where it is kept, per pull request.** Output goes to the gitignored `platform/ui/visual-record/<label>/` (PNGs, plus a Playwright trace zip, `trace: "on"`). A helper script, `platform/ui/e2e/publish.sh <pr-or-branch-slug>`, commits those files to an orphan branch `visual-record` under `<slug>/before|after/` and pushes it, then prints blob URLs pinned to the commit with `?raw=true`. The pull-request description embeds those URLs. Why an orphan branch: the images are kept per pull request and survive the merge, but binaries never enter `main` or the PR diff and never bloat the history that code review reads. Cost: a second branch to know about; images are visible only to those who can read the repo (right for a private repo). The trace is opened with `npx playwright show-trace`.

**Decision: pattern in the Skill.** `pull-request` §2 replaces its `<!-- Task 12 -->` stub with: for a UI change capture `before`, change, capture `after`, publish, embed the URLs in the description (`code-standards` already says the description leads with them). `visual-design`'s line "Until the Playwright record exists, take screenshots by hand" is updated to point at it. The commands live in the README's visual-record section, which the Skill references.

**Structure.**

```mermaid
flowchart LR
    B[before: run on base] --> R[(platform/ui/visual-record)]
    A[after: run on change] --> R
    R -->|publish.sh| O[(orphan branch visual-record/slug)]
    O -->|blob URLs| D[PR description]
```

**Out of scope.** CI wiring and `platform/check` integration, extra fixture apps, a per-component test suite and visual diffing (PWA project Task 1); automatic capture by Core; changing any UI source.

### Plan

1. **Install.** In `platform/ui`: `npm i -D @playwright/test` (pin in the lockfile); `npx playwright install chromium` locally. Do not add the browser download to `platform/check` or CI.
2. **Config.** `platform/ui/playwright.config.ts`: `testDir: "e2e"`, one chromium project, fixed viewport 1280×800, `webServer` running `npm run dev -- --port 4173 --strictPort` with `reuseExistingServer`, `outputDir` `visual-record/.pw` , `use.trace: "on"`. Add `npm` scripts `e2e` (`playwright test`). Add `playwright.config.ts` and `e2e` to `tsconfig.json` `include` so `tsc` checks them; exclude `e2e/**` in vitest (`test.exclude`) and `visual-record/` in `.gitignore`.
3. **Failing test first.** `e2e/visual.spec.ts`: a `beforeEach` that routes `/api/**` to fixtures in `e2e/fixtures.ts` (derive shapes from `src/api.ts` types so a schema change breaks `tsc`). Test: open `#/`, wait for the Inbox heading, `page.screenshot` to `visual-record/${label}/inbox.png`; open the Projects route and do the same. Run it with no fixtures to see it fail, then add them.
4. **Label handling.** Read `process.env.VISUAL_LABEL ?? "after"`; reject any value other than `before`/`after`. Trace zips are copied to the same label folder via `testInfo.attach` / `outputDir` set per label.
5. **`e2e/publish.sh`.** Takes a slug and a label folder root; uses a temporary `git worktree` on the orphan branch `visual-record` (created if absent, never touching the working tree), copies `before/` and `after/` into `<slug>/`, commits, `git push origin visual-record`, prints `https://github.com/<owner>/<repo>/blob/<sha>/<slug>/<label>/<file>?raw=true` lines (owner/repo from `git remote get-url origin`). Slug is validated (`[a-z0-9-]+`). Test by running it in a scratch repository with a local bare remote.
6. **Exercise it.** Capture `before` and `after` on this very branch (no UI change, so identical), run `publish.sh` against the real remote with slug `task-12-playwright-visual-record`, open one URL, and open one trace with `show-trace` (or check the zip lists its `trace.trace`). Put the URLs in the pull request description as the first exercise.
7. **Skills and docs.** Replace the `pull-request` stub (§2) with the before/after/publish/embed pattern and the commands; update `visual-design` item 3; add a short "Visual record" section to `README.md` (setup `npx playwright install chromium`, `npm run e2e`, `VISUAL_LABEL`, `publish.sh`). Each fact appears once; the Skill refers to the README for commands it does not need to repeat. Update the roadmap's open question on Playwright's home as answered.
8. **Verify.** `platform/check` (with `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` unset) still passes, including `tsc` over the new files and `vitest` ignoring `e2e`; the Skill layout test passes; `npm run e2e` passes twice with byte-stable-enough screenshots (same size, no failures); `git status` shows `visual-record/` ignored.

**Testing.** The spec is the test of the harness (fails without fixtures, passes with); `tsc` types the fixtures against the generated API types; `publish.sh` is run on a scratch bare remote and once for real; `platform/check` proves nothing else moved.

### As built

- Built as planned, with these departures. The harness has a third file, `e2e/label.ts`, so `playwright.config.ts` and the spec share one `VISUAL_LABEL` check (the config sets `outputDir` per label, so each label's traces sit under `visual-record/<label>/trace/`). The spec also mocks the live-update WebSocket with `page.routeWebSocket` (the plan said "left unconnected", but an unanswered socket made Vite's proxy log errors). `@types/node` is added as a dev dependency so `tsc` can check the config, and `vite.config.ts` now imports `defineConfig` from `vitest/config` to carry `test.exclude`. `publish.sh` also copies each trace zip next to the screenshots, as `<test>.zip`, so traces are kept with the images.
- The fixture Inbox uses `decide` and `review` Notes, because the Inbox groups only `review`, `steer`, `decide` and `info` as open Notes.
- Checked: the spec failed with no fixtures and passes with them, twice (1280×800 PNGs); `publish.sh` ran on a scratch bare remote (new and repeat run, bad slug rejected) and once for real to `visual-record` (slug `task-12-playwright-visual-record`); a trace zip lists `trace.trace`.
- Flagged: the harness location (`platform/ui`) was never confirmed by the owner. `publish.sh` prints GitHub URLs only for a github.com remote.

## Task 13: Retire superpowers from owner sessions

### Design

**What and why.** The owner's pi still loads the user-level package `git:github.com/obra/superpowers`, so owner sessions see two competing process sets: upstream's and Development's (implementation-decisions §2, §3). This Task proves nothing upstream is still needed, then removes the package, so owner sessions follow only the Skills in `apps/development/skills/`. It changes no repository file except this section.

**Decision: the checklist is the evidence, and it is the gate.** Every one of the 15 upstream skills is checked against the §2 tables (kept and not used). A kept skill needs a copy in `apps/development/skills/`; a dropped one needs its stated reason to still hold. Result of the check at planning time:

| Superpowers skill | §2 | Development copy or reason |
|---|---|---|
| test-driven-development | kept | `test-first` |
| systematic-debugging | kept | `debugging` |
| verification-before-completion | kept | `verification` |
| requesting-code-review | kept | `giving-review`, `validate` |
| receiving-code-review | kept | `receiving-review` |
| writing-plans | kept | `plan-writing` |
| brainstorming | kept | `project-design` (with `design-writing`, `visual-design`) |
| writing-skills | kept | `skill-writing` |
| using-superpowers | dropped | asks a person first; no one is present in Sessions |
| using-git-worktrees, finishing-a-development-branch | dropped | Core and Development own workspaces, pull requests, merges (`pull-request` Skill covers the pull-request part) |
| executing-plans, subagent-driven-development, dispatching-parallel-agents | dropped | run a whole plan inside one Session, invisible to Core |
| diagnosing-superpowers | dropped | only about superpowers |

All eight kept skills have a copy, so nothing blocks removal.

**Decision: the removal is the owner's act, not the Session's.** The package is in `~/.pi/agent/settings.json` (`packages`), outside any worktree, and a Session works only inside its worktree. The Task delivers the checklist and the exact steps; the owner edits their own settings. Nothing is committed for the removal, so there is no pull request diff beyond the design document.

**Decision: "fresh session works" has a concrete test.** After removal, a new pi session in the repository lists no skill whose source is superpowers (none of the 15 names above except those that Development also names, which come from the repository) and can load a Development Skill (e.g. `test-first`) and run `platform/check`.

**Flag.** The upstream clone under `~/.pi/agent/git/github.com/obra/superpowers` is left for pi to manage; deleting it is optional. Superpowers is still named in historical docs (`docs/roadmap/`, other Projects' designs, `.gitignore`); these are records and are not edited here.

```mermaid
flowchart LR
    C[checklist: 8 kept have copies, 7 dropped reasons hold] --> O[owner removes package from pi settings]
    O --> F[fresh session: no superpowers skill, Development Skills load, check passes]
    F --> D[Task done]
```

**Out of scope.** Any change to Skills, other documents or settings other than the one `packages` entry; the other packages.

### Plan

1. **Checklist.** Re-run the check against the repo at execute time: `ls apps/development/skills/` and confirm each of the eight kept names above exists with a `SKILL.md`; list `~/.pi/agent/git/github.com/obra/superpowers/skills` and confirm every name is in the table (a new upstream skill not in §2 is flagged to the owner, not silently dropped). Record the result in the pull request description or the Step summary.
2. **Owner removes the package.** Instruct the owner to remove `"git:github.com/obra/superpowers"` from `packages` in `~/.pi/agent/settings.json` (or `pi remove git:github.com/obra/superpowers`). The execute Step does not edit outside its worktree: if it cannot, it ends `needs_input` with that instruction as its `question`, asking the owner to confirm when done.
3. **Confirm a fresh session.** In a new pi session in the repository: the skill list contains none of the superpowers-only skills (`using-superpowers`, `executing-plans`, `subagent-driven-development`, `dispatching-parallel-agents`, `using-git-worktrees`, `finishing-a-development-branch`, `diagnosing-superpowers`, and each kept name appears only from `apps/development/skills/`); `test-first` loads; `platform/check` passes.
4. **Report.** Add an "As built" note to this section with the checklist result and the confirmation, and finish. If the owner reports a regression, restore the package entry and record which skill lacked a copy.

**Testing.** The checklist table is the check of coverage; the fresh-session listing and `platform/check` are the check that nothing was lost. No code changes, so no new automated test.

### As built

- Checklist re-run at execute time: all eight kept names (`test-first`, `debugging`, `verification`, `giving-review`, `validate`, `receiving-review`, `plan-writing`, `project-design` with `design-writing` and `visual-design`, `skill-writing`) exist in `apps/development/skills/` with a `SKILL.md`. The seven dropped skills' reasons still hold.
- The owner removed `git:github.com/obra/superpowers` from pi settings and reported that a fresh pi session lists no superpowers skills. The upstream clone is gone, so its skill list could not be re-listed for new upstream names.
- No repository file changed except this note.

