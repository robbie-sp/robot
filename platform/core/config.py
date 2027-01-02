import tomllib
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, JsonValue

DEFAULT_CONFIG_PATH = Path("~/.config/robot/config.toml")
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_APPS_DIR = REPO_ROOT / "apps"


def _expand_path(value: str | Path) -> Path:
    return Path(value).expanduser()


ExpandedPath = Annotated[Path, BeforeValidator(_expand_path)]


class Config(BaseModel):
    """Core configuration; every field has a default.

    `backup_dir` of `None` means `<runtime_dir>/backups`.
    `apps` holds each app's `[apps.<name>]` table, validated by that app's runtime.
    `session_env` adds to or replaces variables of a Session's environment
    (`core.work.sessions.environment`); each value is used as written.
    """

    model_config = ConfigDict(extra="forbid")

    port: int = 8765
    runtime_dir: ExpandedPath = Path("~/.local/share/robot").expanduser()
    owner_github_login: str = "robbie-sp"
    max_sessions: int = 2
    broker_enabled: bool = False
    github_sweep_minutes: int = 10
    session_sweep_seconds: int = 60
    trigger_tick_seconds: int = 30
    trigger_grace_seconds: int = 120
    session_timeout_minutes: int = 120
    # Only squash: Core updates a pull request by merging its base into it, and
    # squashing keeps those merge commits out of the merged history.
    merge_method: Literal["squash"] = "squash"
    pi_args: list[str] = [
        "--no-extensions",
        "--no-skills",
        "--no-prompt-templates",
        "--no-themes",
        "--no-context-files",
    ]
    pi_model: str = "anthropic/claude-sonnet-5-6"
    core_repo: str = "robbie-sp/robot"
    core_ref: str = "main"
    pi_command: list[str] = ["pi"]
    session_env: dict[str, str] = {}
    gh_bin: str = "gh"
    gh_timeout_s: int = 120
    git_timeout_s: int = 600
    git_remote_template: str = "https://github.com/{repo}.git"
    git_user_name: str = "robot"
    git_user_email: str = "13321909+robbie-sp@users.noreply.github.com"
    backup_dir: ExpandedPath | None = None
    backup_keep_days: int = 14
    apps_dir: ExpandedPath = DEFAULT_APPS_DIR
    checkout_dir: ExpandedPath = Path("~/robot-core").expanduser()
    update_timeout_s: int = 1200
    apps: dict[str, dict[str, JsonValue]] = {}


def load_config(path: Path | None = None) -> Config:
    """Read the TOML config at `path`; a missing file means defaults."""
    config_path = (path or DEFAULT_CONFIG_PATH).expanduser()
    if not config_path.exists():
        return Config()
    with config_path.open("rb") as f:
        return Config.model_validate(tomllib.load(f))
