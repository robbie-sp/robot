from pathlib import Path

from alembic import context
from sqlalchemy import create_engine

import core.schema  # noqa: F401  (registers every model on Base.metadata)
from core.config import DEFAULT_APPS_DIR
from core.db import Base
from core.registry import import_object, load_manifests

config = context.config


def _import_app_runtimes() -> None:
    """Import each app's runtime, which registers the app's models.

    The apps are those in the `apps_dir` main option, set by `alembic_config`;
    run through the Alembic CLI, the repo's `apps/`.
    """
    apps_dir = config.get_main_option("apps_dir")
    for manifest in load_manifests(Path(apps_dir) if apps_dir else DEFAULT_APPS_DIR):
        import_object(manifest.runtime)


_import_app_runtimes()
target_metadata = Base.metadata


def _url() -> str:
    url = context.get_x_argument(as_dictionary=True).get(
        "url"
    ) or config.get_main_option("sqlalchemy.url")
    if not url:
        msg = "no database URL: set sqlalchemy.url or pass `-x url=sqlite:///<path>`"
        raise RuntimeError(msg)
    return url


def run_migrations_offline() -> None:
    context.configure(
        url=_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_url())
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
