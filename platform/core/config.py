import tomllib
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, BeforeValidator

DEFAULT_CONFIG_PATH = Path("~/.config/robot/config.toml")
REPO_ROOT = Path(__file__).resolve().parents[2]


def _expand_path(value: str | Path) -> Path:
    return Path(value).expanduser()


ExpandedPath = Annotated[Path, BeforeValidator(_expand_path)]


class Config(BaseModel):
    """Core configuration; every field has a default."""

    port: int = 8765
    runtime_dir: ExpandedPath = Path("~/.local/share/robot").expanduser()
    owner_github_login: str = "robbie-sp"
    repos: list[str] = ["robbie-sp/robot"]
    max_sessions: int = 2
    github_sweep_minutes: int = 10
    session_timeout_minutes: int = 120
    validate_max_rounds: int = 2
    merge_method: str = "squash"
    pi_args: list[str] = []
    core_repo: str = "robbie-sp/robot"
    pi_command: list[str] = ["pi"]
    gh_bin: str = "gh"
    git_remote_template: str = "https://github.com/{repo}.git"
    git_user_name: str = "robot"
    git_user_email: str = "13321909+robbie-sp@users.noreply.github.com"
    apps_dir: ExpandedPath = REPO_ROOT / "apps"
    checkout_dir: ExpandedPath = Path("~/robot-core").expanduser()


def load_config(path: Path | None = None) -> Config:
    """Read the TOML config at `path`; a missing file means defaults."""
    config_path = (path or DEFAULT_CONFIG_PATH).expanduser()
    if not config_path.exists():
        return Config()
    with config_path.open("rb") as f:
        return Config.model_validate(tomllib.load(f))
