from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from core.registry.loader import import_object, load_manifests

if TYPE_CHECKING:
    from core.config import Config
    from core.registry.manifest import Manifest
    from core.registry.runtime import AppRuntime


@dataclass(frozen=True)
class InstalledApp:
    """An installed app: its manifest and its runtime."""

    manifest: Manifest
    runtime: AppRuntime


def load_apps(config: Config) -> dict[str, InstalledApp]:
    """Load every app in `config.apps_dir`, each runtime built from its config table.

    Raises `ValueError` if `config.apps` has a table for an app that isn't installed.
    """
    manifests = {m.name: m for m in load_manifests(config.apps_dir)}
    unknown = sorted(set(config.apps) - set(manifests))
    if unknown:
        msg = f"config has [apps.<name>] tables for apps not installed: {
            ', '.join(unknown)
        }"
        raise ValueError(msg)
    apps = {}
    for name, manifest in manifests.items():
        runtime_class = cast("type[AppRuntime]", import_object(manifest.runtime))
        app_config = runtime_class.config_model.model_validate(
            config.apps.get(name, {})
        )
        apps[name] = InstalledApp(manifest, runtime_class(app_config))
    return apps


def front_door_of(apps: dict[str, InstalledApp]) -> str:
    """Name the app that receives owner Notes not about a Project.

    It is the one app whose manifest says `front_door: true`, else the only app.
    """
    marked = [name for name, app in apps.items() if app.manifest.front_door]
    if len(marked) > 1:
        msg = f"more than one front door: {', '.join(marked)}"
        raise ValueError(msg)
    if marked:
        return marked[0]
    if len(apps) == 1:
        return next(iter(apps))
    msg = f"no front door among apps: {', '.join(apps)}"
    raise ValueError(msg)
