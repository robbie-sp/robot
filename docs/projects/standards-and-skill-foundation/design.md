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

1. **Probe first.** On a clean clone of the branch, with `ROBOT_SESSION_ID`/`ROBOT_STEP_ID` unset and no `~/.config`/Core state, run `platform/check` and note anything that needs the host (installed CLIs, a git identity, network, ports). Fix tests that assume the host only if the fix is small; otherwise list the dependency in the workflow's setup step.
2. Add `.github/workflows/check.yml`:
   - Triggers: `pull_request` and `push` to `main`. Top-level `permissions: contents: read`; `concurrency` cancels superseded runs per ref.
   - One job, `check`, on `ubuntu-latest`, `timeout-minutes: 15`.
   - Steps: `actions/checkout`; `astral-sh/setup-uv` with caching keyed on `uv.lock`, then `uv sync --locked`; `actions/setup-node` with the Node major from `platform/ui/package.json` engines (add `.nvmrc` only if none exists) and `cache: npm` on `platform/ui/package-lock.json`; `git config --global user.name/user.email` if step 1 shows the tests commit; finally `platform/check`.
   - Pin third-party actions to a major version tag.
   - The workflow calls the script and nothing else, so CI and local checks cannot diverge (no check logic in YAML).
3. Make the failing check block: a failing job gives a failing status by itself. Enforcing that merging needs it is a repository setting (branch protection or a ruleset requiring `check` on `main`). The agent cannot and must not change settings, so the Task's PR description tells the owner to enable "Require status checks: check". Record that in `README.md` (Checking section: "CI runs `platform/check` on every pull request").
4. Prove the gate: push the branch and open the PR; confirm the run is green. Push a throwaway commit that breaks a test (and again a UI type error) to confirm the status goes red, then revert it. Keep both runs in the PR history.
5. Run `platform/check` locally to confirm the branch is clean.

**Testing.** The workflow itself is the test: a green run on the PR, and red runs for a deliberate Python failure and a deliberate UI failure. Locally, `actionlint` (if available; otherwise YAML parse) on the workflow file.

### Design

**Decision: GitHub Actions, not a runner on rob-mini.** The repo is on GitHub (`robbie-sp/robot`), `check` needs only `uv` and Node, both one-line setup actions, and hosted runners give a clean machine on every run, which is what a gate needs. A self-hosted runner on rob-mini would execute pull-request code on the machine that holds Core, the stores and credentials, would need maintaining, and shares state with the running platform, so results could depend on it. It would only be needed if the tests required the host. Step 1 tests that assumption; if the tests do need host things (a CLI, a port), the preferred fix is to install or fake them in CI, and rob-mini is the fallback only if that is not possible. Cost: Actions minutes. A private repo's free quota is ample for one short job per PR.

**One job, one script.** Splitting Python and UI into parallel jobs would be faster, but the check script is the single definition of "passing" (AGENTS.md, README). Calling it keeps one source of truth and makes required-check configuration a single name. Revisit only if runtime passes a few minutes.

**Reproducibility.** `uv sync --locked` fails if `uv.lock` is stale; `npm ci` (already in the script) does likewise for the UI. Python version comes from `pyproject.toml`, not hard-coded in the workflow. Caches are keyed on lockfiles.

**Safety.** Read-only token, no secrets, no `pull_request_target`, so fork or agent branches cannot reach credentials. Development Sessions open PRs from branches in the same repo, so `pull_request` covers them; `push` to `main` catches a bad merge.

**Out of scope.** Branch-protection settings (owner), the Playwright visual record (Task 12, which may later add a job or artefact to this workflow), and any process Skill text (Tasks 4–10). `README.md` gets one sentence only.
