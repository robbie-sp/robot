import json
import tempfile
from pathlib import Path

from core.client.app import create_app
from core.config import Config
from core.notifier import Notifier
from core.wiring import build_services


def schema_json() -> str:
    """Core's OpenAPI schema as JSON with sorted keys, so it is byte-stable."""
    with tempfile.TemporaryDirectory() as runtime_dir:
        services = build_services(Config(runtime_dir=Path(runtime_dir)))
        try:
            app = create_app(services, Notifier(services.engine, services.bus), {})
            return json.dumps(app.openapi(), indent=2, sort_keys=True)
        finally:
            services.engine.dispose()


if __name__ == "__main__":
    print(schema_json())  # noqa: T201
