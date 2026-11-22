from typing import TYPE_CHECKING

from core import inbox, sources, work
from core.client.requests import CoreRestartRequested
from core.db import make_engine, migrate
from core.history import Bus
from core.policy import Policy
from core.registry import install, load_manifests
from core.route import Router, register_route
from core.services import Services
from core.tools import github as github_tool
from core.tools.github import GhCli, GitHubTool

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.config import Config
    from core.history import FactRow
    from core.route import Request

RUNTIME_SUBDIRECTORIES = ("artifacts/sessions", "repos", "worktrees")


def _core_restart_stub(_db: Session, _row: FactRow, _request: Request) -> None:
    msg = "CoreRestartRequested handler is registered by the client (Task 12)"
    raise NotImplementedError(msg)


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
    router.register(CoreRestartRequested, _core_restart_stub)
    services = Services(config, make_engine(db_path), Bus(), router, github)
    with services.transaction() as db:
        for manifest in load_manifests(config.apps_dir):
            install(db, manifest)
        sources.seed_owner(db, config.owner_github_login)
    return services
