import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

import uvicorn
from fastapi import FastAPI  # noqa: TC002 (the dataclass field type)

from core import inbox, sources, work
from core.client import restart
from core.client.app import create_app
from core.client.requests import CoreRestartRequested
from core.db import make_engine, migrate
from core.history import Bus, Subscriber, SubscriberRunner
from core.notifier import Notifier
from core.policy import Policy
from core.registry import import_object, install, load_manifests
from core.route import Router, register_route
from core.services import Services
from core.sources import SweepSchedule
from core.tools import github as github_tool
from core.tools.github import GhCli, GitHubTool
from core.work.sessions.runner import SessionRunner
from development.steps import DevelopmentSessions

if TYPE_CHECKING:
    from collections.abc import Callable

    from sqlalchemy.orm import Session

    from core.config import Config
    from core.history import FactRow
    from core.registry import Manifest
    from core.route import Request

RUNTIME_SUBDIRECTORIES = ("artifacts/sessions", "repos", "worktrees")


class SubscriberStopped(RuntimeError):  # noqa: N818
    """A subscriber failed and stopped; Core cannot go on without it."""


def build_services(config: Config, github: GitHubTool | None = None) -> Services:
    """Prepare the runtime directory and database, then register every component."""
    for subdirectory in RUNTIME_SUBDIRECTORIES:
        (config.runtime_dir / subdirectory).mkdir(parents=True, exist_ok=True)
    db_path = config.runtime_dir / "core.db"
    migrate(db_path)
    if github is None:
        github = GhCli(
            config.runtime_dir,
            config.gh_bin,
            config.git_remote_template,
            config.git_user_name,
            config.git_user_email,
        )
    router = Router(Policy())
    inbox.register(router, config.repos, work.project_is_active)
    work.register(router, github)
    github_tool.register(router, github, config.merge_method)
    sources.register(router, github)
    register_route(router)

    def restart_core(_db: Session, _row: FactRow, _request: Request) -> None:
        restart.perform(config.checkout_dir)

    router.register(CoreRestartRequested, restart_core)
    services = Services(config, make_engine(db_path), Bus(), router, github)
    with services.transaction() as db:
        for manifest in load_manifests(config.apps_dir):
            install(db, manifest)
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
    """Build the services, then each app's Manager, the loops and the HTTP app."""
    services = build_services(config, github)
    managers = [
        cast("Callable[[Services, Manifest], Subscriber]", import_object(m.manager))(
            services, m
        )
        for m in load_manifests(config.apps_dir)
    ]
    notifier = Notifier(services.engine, services.bus)
    return Core(
        services=services,
        subscribers=SubscriberRunner(services.engine, services.bus, managers),
        sessions=SessionRunner(services, {"development": DevelopmentSessions()}),
        sweeps=SweepSchedule(
            services.engine,
            services.bus,
            services.router,
            config.github_sweep_minutes,
        ),
        notifier=notifier,
        app=create_app(services, notifier),
    )


def _recover_sessions(core: Core) -> None:
    with core.services.transaction() as db:
        core.sessions.recover(db)


async def _fail_when_a_subscriber_stops(subscribers: SubscriberRunner) -> None:
    await subscribers.failed.wait()
    stopped = ", ".join(
        f"{name}: {error}" for name, error in subscribers.stopped.items()
    )
    msg = f"subscribers stopped: {stopped}"
    raise SubscriberStopped(msg)


async def run_core(core: Core) -> None:
    """Recover, catch up, then run every loop and the server until the server stops.

    Any loop that raises, or any subscriber that stops, ends the run with an
    error, so the process exits non-zero and systemd restarts Core.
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
                _fail_when_a_subscriber_stops(core.subscribers),
            )
        ]
        await server.serve()
        for loop in loops:
            loop.cancel()
