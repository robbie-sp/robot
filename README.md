# Robot

A personal AI steward. The code of its platform lives in `platform/` (Core, a Python package `core`, and its client UI), `apps/` (platform apps) and `deploy/` (installer and systemd unit). The rest of the repository is domain context and skill definitions for the legacy system that the platform replaces.

## Prerequisites

- [`uv`](https://docs.astral.sh/uv/)
- Node.js and npm (for `platform/ui` and the pinned pi extensions)

## Setup

```sh
uv sync
(cd platform/ui && npm ci)
platform/setup
```

`platform/setup` installs the pinned pi extensions a review Session names (`apps/development/extensions`). A Session's profile fails without them, and so do the tests that run one. Development runs it in every Session's worktree before the agent starts.

## Build and run

Build the client UI, which Core serves from `platform/ui/dist`:

```sh
(cd platform/ui && npm run build)
```

Start Core (defaults apply when `~/.config/robot/config.toml` is absent; it listens on port 8765):

```sh
uv run python -m core
```

For UI development, run `npm run dev` in `platform/ui`; Vite proxies `/api` to Core on port 8765.

To run Core as a systemd user unit, use `deploy/install.sh`.

## Check

```sh
platform/check
```

It runs, in order, and stops at the first failure: `ruff check`, `ruff format --check`, `pyrefly check`, `platform/setup` (so `platform/check tests` gets it too), `pytest` (in parallel, a worker per CPU up to 8), `python -m core migrations-check`, and the UI check (`npm ci` then `npm run check` in `platform/ui`: API types, `tsc`, `vitest`, `vite build`).

The check's `pytest` run takes a per-user lock (`flock`), so runs from several worktrees queue instead of overloading the machine; a waiting run says so.

To run only some tests, use `platform/check tests <pytest argument>...` (files, directories, `file::test`, any pytest option): it takes the same lock and workers. Add `-n 0` to run them serially when debugging. A direct `uv run pytest` is serial and takes no lock.

`lint` includes `lint-imports`, which enforces the import contracts in `pyproject.toml`: Core imports no app, and the apps do not import each other.

### Deep checks

```sh
platform/check deep <path>...
```

Duplication and dead code over the given paths, for a reviewer to read rather than for a gate. Each path is routed by language:

| Path | Tools |
|---|---|
| `*.py` | vulture (dead code) and pylint `duplicate-code` |
| `*.ts`, `*.tsx`, `*.mts`, `*.cts` | jscpd (duplicates) and knip (dead code), pinned in `platform/ui` |
| a directory | all four; each tool reads only its own language's files in it |
| anything else, or a missing path | ignored, with a note on stderr |

A tool with no path of its language is skipped with a one-line message. Knip decides "unused" from the whole `platform/ui` project, so it runs on all of it and `platform/ui/scripts/deep-dead.mjs` keeps only the findings under the given paths. Run `npm ci` in `platform/ui` first (or `platform/check ui`), or jscpd and knip cannot run.

Findings never fail the run: it exits non-zero only when a tool could not run at all, and the other tools still run. It is not part of `all`, because its findings need judgement. `platform/vulture_whitelist.py` holds the names a framework reads by convention, which vulture cannot see used.

Mutation testing was tried and removed; the reason and the way back are in [`context/development/implementation-decisions.md`](context/development/implementation-decisions.md) §8.

`platform/check` also takes `python`, `lint`, `types`, `tests` or `ui` to run one part. CI runs the same checks as separate jobs (using the official ruff, pyrefly and gitleaks actions where they exist, and `platform/check tests` / `ui` otherwise), plus a CI-only secrets scan and a `gate` job that succeeds only if all the others do.

## Visual record

A Playwright harness in `platform/ui` captures screenshots and a trace of the UI against fixture data (no Core, database or Python). It is a Session tool, not part of `platform/check`.

```sh
cd platform/ui
npx playwright install chromium            # once per machine
VISUAL_LABEL=before npm run e2e            # on the unchanged base
VISUAL_LABEL=after npm run e2e             # on the change (the default label)
e2e/publish.sh <slug>                      # slug: [a-z0-9-]+, e.g. task-12-playwright-visual-record
```

`npm run e2e` writes PNGs to `platform/ui/visual-record/<label>/` (gitignored) and a trace per test under `visual-record/<label>/trace/`, and fails a test whose page logs a console error or throws; open one with `npx playwright show-trace <trace.zip>`. `publish.sh` commits the files to the orphan branch `visual-record` under `<slug>/before|after/`, so images are kept per pull request and survive the merge without entering `main` or the diff, pushes it, and prints blob URLs (`?raw=true`) for the pull request description. Fixtures are in `platform/ui/e2e/fixtures.ts`, typed from the API types, so a schema change breaks `tsc`.

## Skills

Skills live in `apps/development/skills/<name>/SKILL.md`, with any supporting files beside them. `name` must equal the directory name (lowercase letters, digits, single hyphens, at most 64 characters) and `description` is required (at most 1024 characters). Pi loads them through `.pi/settings.json`, the one file that names this dependency; it takes effect for a pi session started at the repository root (or a worktree root) once the project is trusted (the owner's trust prompt, or `pi -a` in print mode); an untrusted project loads no Skills. Run `/reload` in a session after editing a Skill, and `platform/check` to validate the layout. A Step's Session loads only the Skills that `STEP_SKILLS` in `apps/development/development/steps.py` names for its kind, so a new Skill is named there.

## Layout

| Path | Contents |
| --- | --- |
| [`AGENTS.md`](AGENTS.md) | Orientation for agents; routes to the documents below |
| [`context/`](context/) | Platform and Development specifications, architecture, decisions |
| [`platform/`](platform/) | Core and its client UI |
| [`apps/`](apps/) | Platform apps, one directory each, and `apps/shared/` (what apps share) |
| [`deploy/`](deploy/) | Installer and systemd units |
| [`docs/`](docs/) | Roadmap, research notes and the Agentic review design |
| [`robot/`](robot/) | Legacy system: architecture, orchestrator, skills |
| [`scheduler/`](scheduler/), [`kid-admin/`](kid-admin/), [`fitness/`](fitness/) | Legacy domain context |
