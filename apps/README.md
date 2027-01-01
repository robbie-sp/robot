# Apps

One directory per app. Core finds them here and imports none by name. What an app is, and what it may change, is in [architecture: apps](../docs/architecture/apps.md).

| App | What it does |
|---|---|
| [development](development/README.md) | Changes to the owner's repositories |
| [noticeboard](noticeboard/README.md) | The front door |

[`shared/`](shared/README.md) holds what apps share.

## Writing an app

Start from the noticeboard, the smallest app. An app is:

- `manifest.yaml`, validated by [`Manifest`](../platform/core/registry/manifest.py);
- a package holding the class the manifest's `runtime` names, which implements [`AppRuntime`](../platform/core/registry/runtime.py);
- `pyproject.toml`, and an entry in the root workspace;
- `migrations/`, its own Alembic branch, if it has tables;
- `tests/`.

Core validates the app's `[apps.<name>]` config table with the runtime's `config_model`. An app imports Core; Core and other apps never import it, which `lint-imports` enforces.
