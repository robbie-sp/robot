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
