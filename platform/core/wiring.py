import asyncio
import json
import logging
import shutil
from dataclasses import dataclass
from typing import TYPE_CHECKING

import uvicorn
from alembic.runtime.migration import MigrationContext
from fastapi import FastAPI  # noqa: TC002 (the dataclass field type)
from sqlalchemy import event

from core import broker as broker_package
from core import gateway as gateway_package
from core import inbox, sources, work
from core.broker import Broker
from core.client import restart
from core.client.app import create_app
from core.client.facts import CoreRestartFailed
from core.client.requests import CoreRestartRequested
from core.db import make_engine, migrate
from core.gateway import Gateway, check_credential_file
from core.history import Bus, FactContext, SubscriberRunner, append, skip
from core.notifier import Notifier
from core.policy import Policy, seed_owner
from core.registry import front_door_of, install, load_apps
from core.route import Router, register_route
from core.services import Services
from core.sources import SweepHealth, SweepSchedule
from core.tools import github as github_tool
from core.tools.github import GhCli, GitHubTool
from core.triggers.register import register as register_triggers
from core.triggers.scheduler import Scheduler
from core.triggers.sync import sync as sync_triggers
from core.work.sessions.runner import SessionRunner

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.config import Config
    from core.history import FactRow
    from core.route import Handler, Request

logger = logging.getLogger(__name__)

CLIENT_PRINCIPAL = "core:client"
RUNTIME_SUBDIRECTORIES = ("artifacts/sessions", "worktrees")
LAST_GOOD_FILE = "last-good.json"
ROLLED_BACK_FILE = "rolled-back.json"
SERVER_START_POLL_S = 0.1


def _restart_core_handler(services: Services) -> Handler:
    """Handle `CoreRestartRequested` by asking for the update after the Request commits.

    A rollback drops the pending restart.
    """

    def restart_core(db: Session, _row: FactRow, request: Request) -> None:
        if not isinstance(request, CoreRestartRequested):
            msg = f"expected CoreRestartRequested, got {type(request).__name__}"
            raise TypeError(msg)
        mode = request.mode
        event.listen(
            db,
            "after_commit",
            lambda _db: services.restart.request(mode),
            once=True,
        )

    return restart_core


def record_last_good(services: Services) -> None:
    """Record that Core started: its checkout's commit and the migration heads.

    Writes `<runtime>/last-good.json`, which `deploy/rollback.sh` rolls back to.
    The UI the last update replaced is no longer needed to roll back, so it goes.
    """
    config = services.config
    with services.engine.connect() as connection:
        heads = sorted(MigrationContext.configure(connection).get_current_heads())
    last_good = config.runtime_dir / LAST_GOOD_FILE
    written = last_good.with_name(f"{LAST_GOOD_FILE}.tmp")
    written.write_text(
        json.dumps({"commit": restart.git_head(config.checkout_dir), "heads": heads})
    )
    written.replace(last_good)
    previous_ui = config.checkout_dir / restart.PREVIOUS_UI
    if previous_ui.exists():
        shutil.rmtree(previous_ui)


def record_rollback(services: Services) -> None:
    """Record a rollback by `deploy/rollback.sh` as a `CoreRestartFailed`.

    The script leaves `<runtime>/rolled-back.json` ({"from", "to", "at"}); it
    goes once the Fact is committed, so each rollback is recorded once.
    """
    rolled_back_file = services.config.runtime_dir / ROLLED_BACK_FILE
    if not rolled_back_file.exists():
        return
    rolled_back = json.loads(rolled_back_file.read_text())
    error = (
        f"rolled back from {rolled_back['from']} to {rolled_back['to']} "
        f"at {rolled_back['at']}: the new code failed to start"
    )
    with services.transaction() as db:
        append(
            db, CoreRestartFailed(error=error), FactContext(principal=CLIENT_PRINCIPAL)
        )
    rolled_back_file.unlink()


def build_services(config: Config, github: GitHubTool | None = None) -> Services:
    """Load the apps, prepare the runtime directory and database, then register.

    Every component's handlers are registered and every app installed.
    """
    apps = load_apps(config)
    front_door = front_door_of(apps)
    for subdirectory in RUNTIME_SUBDIRECTORIES:
        (config.runtime_dir / subdirectory).mkdir(parents=True, exist_ok=True)
    db_path = config.runtime_dir / "core.db"
    migrate(db_path, config.apps_dir)
    if github is None:
        github = GhCli(
            config.runtime_dir,
            config.gh_bin,
            config.git_remote_template,
            config.git_user_name,
            config.git_user_email,
            gh_timeout_s=config.gh_timeout_s,
            git_timeout_s=config.git_timeout_s,
        )
    router = Router(Policy())
    inbox.register(router, apps, front_door, work.active_project_app)
    work.register(router, apps)
    github_tool.register(router, github, config.merge_method, config.core_repo)
    broker_package.register(router, config.runtime_dir)
    gateway_package.register(router, config.gateway_prices)
    register_triggers(router, apps)
    register_route(router)

    def record_restart_failure(error: str) -> None:
        with services.transaction() as db:
            append(
                db,
                CoreRestartFailed(error=error),
                FactContext(principal=CLIENT_PRINCIPAL),
            )

    services = Services(
        config,
        make_engine(db_path),
        Bus(),
        router,
        github,
        apps,
        front_door,
        SweepHealth(),
        restart.RestartCoordinator(
            config.checkout_dir, config.update_timeout_s, record_restart_failure
        ),
    )
    sources.register(router, sources.installed_readers(apps), services)
    router.register(CoreRestartRequested, _restart_core_handler(services))
    with services.transaction() as db:
        for installed in apps.values():
            install(db, installed.manifest)
            sync_triggers(db, router, installed.manifest)
        seed_owner(db, config.owner_github_login)
    return services


@dataclass
class Core:
    """Everything Core runs: its services, its loops and its HTTP app."""

    services: Services
    subscribers: SubscriberRunner
    sessions: SessionRunner
    sweeps: SweepSchedule
    triggers: Scheduler
    notifier: Notifier
    app: FastAPI
    broker: Broker | None = None
    gateway: Gateway | None = None


def build_core(config: Config, github: GitHubTool | None = None) -> Core:
    """Build the services, then each app's Manager, the loops and the HTTP app.

    A subscriber that stops makes the Notifier tell clients to refetch health.
    Every Request type in scope must have a handler, and every handler a scope.
    """
    services = build_services(config, github)
    managers = {
        name: installed.runtime.manager(services, installed.manifest)
        for name, installed in services.apps.items()
    }
    notifier = Notifier(services.engine, services.bus)
    scheduler = Scheduler(services)
    subscribers = SubscriberRunner(
        services.engine,
        services.bus,
        [*managers.values(), work.Sequencer(services, managers), scheduler],
        on_stop=notifier.health_changed,
    )
    skip.register(services.router, subscribers)
    services.router.assert_complete()
    session_broker = Broker(services) if config.broker_enabled else None
    gateway = None
    if config.gateway_enabled:
        check_credential_file(config.gateway_credential_file)
        gateway = Gateway(services)
    return Core(
        services=services,
        subscribers=subscribers,
        sessions=SessionRunner(
            services,
            {
                name: installed.runtime.sessions
                for name, installed in services.apps.items()
            },
            session_broker,
            gateway,
        ),
        sweeps=SweepSchedule(
            services.engine,
            services.bus,
            services.router,
            config.github_sweep_minutes,
            sources.installed_readers(services.apps),
            services.sweep_health,
        ),
        triggers=scheduler,
        notifier=notifier,
        app=create_app(services, notifier, subscribers.stopped),
        broker=session_broker,
        gateway=gateway,
    )


def _recover_sessions(core: Core) -> None:
    with core.services.transaction() as db:
        core.sessions.recover(db)


async def _once_serving(core: Core, server: uvicorn.Server) -> None:
    """Once the server serves, record any rollback, then `last-good.json`.

    Failing to record `last-good.json` is logged and Core keeps serving.
    """
    while not server.started:  # noqa: ASYNC110 (uvicorn has no event for it)
        await asyncio.sleep(SERVER_START_POLL_S)
    await asyncio.to_thread(record_rollback, core.services)
    try:
        await asyncio.to_thread(record_last_good, core.services)
    except Exception:
        logger.exception("recording last-good.json failed; Core keeps serving")


async def run_core(core: Core) -> None:
    """Recover, catch up, then run every loop and the server until the server stops.

    A subscriber that stops, even while catching up, does not end the run: the
    UI reports it from `GET /api/health`. Any loop that raises ends the run with
    an error, so the process exits non-zero and systemd restarts Core. Once the
    server is serving, Core records `last-good.json`.
    """
    await asyncio.to_thread(_recover_sessions, core)
    await asyncio.to_thread(core.subscribers.catch_up_all)
    server = uvicorn.Server(
        uvicorn.Config(core.app, host="127.0.0.1", port=core.services.config.port)
    )
    async with asyncio.TaskGroup() as group:
        loops = [
            group.create_task(loop)
            for loop in (
                core.subscribers.run(),
                core.sessions.run(),
                core.sweeps.run(),
                core.triggers.run(),
                core.notifier.run(),
                _once_serving(core, server),
            )
        ]
        if core.broker is not None:
            loops.append(group.create_task(core.broker.run()))
        if core.gateway is not None:
            loops.append(group.create_task(core.gateway.run()))
        await server.serve()
        for loop in loops:
            loop.cancel()
