# Robot

A personal AI steward: a platform that runs apps on the owner's machine. [`docs/`](docs/README.md) says what to read.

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

For UI development and screenshots, see [`platform/ui/`](platform/ui/README.md). To run Core as a service, see [`deploy/`](deploy/README.md).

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

`platform/check` also takes `python`, `lint`, `types`, `tests` or `ui` to run one part. CI runs the same checks as separate jobs (using the official ruff, pyrefly and gitleaks actions where they exist, and `platform/check tests` / `ui` otherwise), plus a CI-only secrets scan and a `gate` job that succeeds only if all the others do.

## Skills

Skills live in `apps/development/skills/<name>/SKILL.md`, with any supporting files beside them. `name` must equal the directory name (lowercase letters, digits, single hyphens, at most 64 characters) and `description` is required (at most 1024 characters). Pi loads them through `.pi/settings.json`, the one file that names this dependency; it takes effect for a pi session started at the repository root (or a worktree root) once the project is trusted (the owner's trust prompt, or `pi -a` in print mode); an untrusted project loads no Skills. Run `/reload` in a session after editing a Skill, and `platform/check` to validate the layout. A Step's Session loads only the Skills that `STEP_SKILLS` in `apps/development/development/steps.py` names for its kind, so a new Skill is named there.

## Layout

| Path | Contents |
| --- | --- |
| [`platform/`](platform/README.md) | Core and its web client |
| [`apps/`](apps/README.md) | Apps, one directory each, and what they share |
| [`deploy/`](deploy/README.md) | Installer and systemd units |
| [`docs/`](docs/README.md) | Specification, architecture and roadmap |
| `.claude/`, `robot/`, `scheduler/`, `kid-admin/`, `fitness/` | Legacy: the Routine-era assistants, kept as reference |
