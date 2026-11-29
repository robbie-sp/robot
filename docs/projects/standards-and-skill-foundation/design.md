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

## Task 6: Roadmap brief: Client UI — PWA, A2UI Views and Linux desktop

### Plan

1. Conform to `docs/roadmap/TEMPLATE.md` (unchanged).
2. Write `docs/roadmap/client-ui-pwa-views-linux.md`. The brief is the single home of the content: Outcome, Scope, Depends on, Parallelism, 14 proposed Tasks in three lanes plus a test harness first and an alignment Task last, Done when, Risks. This section does not repeat it.
3. Check it against platform architecture §12, §13, §20, §21, §23 and §24, the specification's Sessions, implementation-decisions §4 and §5, the other briefs' hand-offs to Client UI, and the existing `platform/ui` and `platform/core/client` (OpenAPI types and a WebSocket already exist).
4. Only that file and this design document change.

Testing: a review pass. Check that relative links resolve, every Client UI item in §24 and §20 maps to a Task or an Out line, and every Task is one PR. `rg` for vocabulary conflicts.

### Design

- **Three lanes.** Shell, transport and auth (Tasks 2–6) is independent of A2UI Views (7–10); both need only the test harness (Task 1). Sessions (11–13) follows the protocol work and Core completion.
- **Build on what exists.** The generated REST types, the WebSocket and browser notifications are already in place, so the Tasks extend them instead of starting over.
- **Order.** HTTPS over `tailscale serve` comes first in Lane A because WebAuthn and Web Push need a stable origin. Rich Note bodies come first in Lane B because they stand alone. Views replace Development's detail panels only after the renderer and read queries exist, as the proof.
- **Boundaries.** View content belongs to each app's project; this one delivers the catalog, renderer and query mechanism. Android verification belongs to the Android brief.
- **Open for the owner:** WebAuthn recovery, the read-query access rule, what steering an Attended Session means, and whether the prototype or the implementation is the reference where they differ.
