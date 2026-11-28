import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING

import uvicorn
from fastapi import FastAPI  # noqa: TC002 (the dataclass field type)
from sqlalchemy import event

from core import inbox, sources, work
from core.client import restart
from core.client.app import create_app
from core.client.facts import CoreRestartFailed
from core.client.requests import CoreRestartRequested
from core.db import make_engine, migrate
from core.history import Bus, FactContext, SubscriberRunner, append, skip
from core.notifier import Notifier
from core.policy import Policy
from core.registry import front_door_of, install, load_apps
from core.route import Router, register_route
from core.services import Services
from core.sources import SweepHealth, SweepSchedule
from core.tools import github as github_tool
from core.tools.github import GhCli, GitHubTool
from core.work.sessions.runner import SessionRunner

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.config import Config
    from core.history import FactRow
    from core.route import Handler, Request

CLIENT_PRINCIPAL = "core:client"
RUNTIME_SUBDIRECTORIES = ("artifacts/sessions", "worktrees")


def _restart_core_handler(services: Services) -> Handler:
    """Handle `CoreRestartRequested` by updating Core after the Request commits.

    A rollback drops the pending restart. A failed update is recorded as a
    `CoreRestartFailed` Fact in a transaction of its own.
    """

    def record_failure(error: str) -> None:
        with services.transaction() as db:
            append(
                db,
                CoreRestartFailed(error=error),
                FactContext(principal=CLIENT_PRINCIPAL),
            )

    def start_update(_db: Session) -> None:
        restart.perform(services.config.checkout_dir, record_failure)

    def restart_core(db: Session, _row: FactRow, _request: Request) -> None:
        event.listen(db, "after_commit", start_update, once=True)

    return restart_core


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
    register_route(router)

    services = Services(
        config,
        make_engine(db_path),
        Bus(),
        router,
        github,
        apps,
        front_door,
        SweepHealth(),
    )
    sources.register(router, sources.installed_readers(apps), services)
    router.register(CoreRestartRequested, _restart_core_handler(services))
    with services.transaction() as db:
        for installed in apps.values():
            install(db, installed.manifest)
        sources.seed_owner(db, config.owner_github_login)
    return services


@dataclass
class Core:
    """Everything Core runs: its services, its loops and its HTTP app."""

    services: Services
    subscribers: SubscriberRunner
    sessions: SessionRunner
    sweeps: SweepSchedule
    notifier: Notifier
    app: FastAPI


def build_core(config: Config, github: GitHubTool | None = None) -> Core:
    """Build the services, then each app's Manager, the loops and the HTTP app.

    A subscriber that stops makes the Notifier tell clients to refetch health.
    Every Request type in scope must have a handler, and every handler a scope.
    """
    services = build_services(config, github)
    managers = [
        installed.runtime.manager(services, installed.manifest)
        for installed in services.apps.values()
    ]
    notifier = Notifier(services.engine, services.bus)
    subscribers = SubscriberRunner(
        services.engine, services.bus, managers, on_stop=notifier.health_changed
    )
    skip.register(services.router, subscribers)
    services.router.assert_complete()
    return Core(
        services=services,
        subscribers=subscribers,
        sessions=SessionRunner(
            services,
            {
                name: installed.runtime.sessions
                for name, installed in services.apps.items()
            },
        ),
        sweeps=SweepSchedule(
            services.engine,
            services.bus,
            services.router,
            config.github_sweep_minutes,
            sources.installed_readers(services.apps),
            services.sweep_health,
        ),
        notifier=notifier,
        app=create_app(services, notifier, subscribers.stopped),
    )


def _recover_sessions(core: Core) -> None:
    with core.services.transaction() as db:
        core.sessions.recover(db)


async def run_core(core: Core) -> None:
    """Recover, catch up, then run every loop and the server until the server stops.

    A subscriber that stops, even while catching up, does not end the run: the
    UI reports it from `GET /api/health`. Any loop that raises ends the run with
    an error, so the process exits non-zero and systemd restarts Core.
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
                core.notifier.run(),
            )
        ]
        await server.serve()
        for loop in loops:
            loop.cancel()
