# Robot

A personal AI steward. The code of its platform lives in `platform/` (Core, a Python package `core`, and its client UI), `apps/` (platform apps) and `deploy/` (installer and systemd unit). The rest of the repository is domain context and skill definitions for the legacy system that the platform replaces.

## Prerequisites

- [`uv`](https://docs.astral.sh/uv/)
- Node.js and npm (for `platform/ui`)

## Setup

```sh
uv sync
(cd platform/ui && npm ci)
```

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

It runs, in order, and stops at the first failure: `ruff check`, `ruff format --check`, `pyrefly check`, `pytest`, `python -m core migrations-check`, and the UI check (`npm ci` then `npm run check` in `platform/ui`: API types, `tsc`, `vitest`, `vite build`).

`platform/check python` and `platform/check ui` run each half alone. CI runs those two parts as separate jobs plus a CI-only secrets scan (gitleaks) on every pull request; `platform/check` locally runs the same code checks.

## Layout

| Path | Contents |
| --- | --- |
| [`AGENTS.md`](AGENTS.md) | Orientation for agents; routes to the documents below |
| [`context/`](context/) | Platform and Development specifications, architecture, decisions |
| [`platform/`](platform/) | Core and its client UI |
| [`apps/`](apps/) | Platform apps, one directory each |
| [`deploy/`](deploy/) | Installer and systemd units |
| [`docs/`](docs/) | Roadmap and Project design documents |
| [`robot/`](robot/) | Legacy system: architecture, orchestrator, skills |
| [`scheduler/`](scheduler/), [`kid-admin/`](kid-admin/), [`fitness/`](fitness/) | Legacy domain context |
