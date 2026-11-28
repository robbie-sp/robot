import configparser
import re
import subprocess
import tomllib
from typing import TYPE_CHECKING

from core.config import REPO_ROOT, Config

if TYPE_CHECKING:
    from pathlib import Path

DEPLOY_DIR = REPO_ROOT / "deploy"
UNIT_PATH = DEPLOY_DIR / "robot-core.service"
INSTALL_SCRIPT = DEPLOY_DIR / "install.sh"


def _parse_unit(path: Path) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str  # type: ignore[assignment,method-assign]
    parser.read(path)
    return parser


def test_unit_restarts_always_and_runs_core() -> None:
    service = _parse_unit(UNIT_PATH)["Service"]
    assert service["Restart"] == "always"
    assert service["RestartSec"] == "2"
    assert "python -m core" in service["ExecStart"]
    assert service["ExecStart"] == "%h/.local/bin/uv run --frozen python -m core"
    assert "--project" not in service["ExecStart"]
    assert service["WorkingDirectory"] == "%h/robot-core"
    assert service["Environment"] == (
        "PATH=%h/.local/bin:%h/.npm-global/bin:/usr/local/bin:/usr/bin:/bin"
    )


def test_unit_reads_optional_env_file() -> None:
    service = _parse_unit(UNIT_PATH)["Service"]
    assert service["EnvironmentFile"] == "-%h/.config/robot/env"


def test_unit_installs_into_default_target() -> None:
    assert _parse_unit(UNIT_PATH)["Install"]["WantedBy"] == "default.target"


def test_install_script_is_valid_bash() -> None:
    result = subprocess.run(
        ["bash", "-n", str(INSTALL_SCRIPT)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_install_script_is_executable() -> None:
    assert INSTALL_SCRIPT.stat().st_mode & 0o111


def test_install_script_writes_loadable_default_config() -> None:
    script = INSTALL_SCRIPT.read_text()
    match = re.search(r"<<'CONFIG_EOF'\n(.*?)\nCONFIG_EOF\n", script, re.DOTALL)
    assert match, "install.sh has no CONFIG_EOF heredoc"
    parsed = tomllib.loads(match.group(1))
    assert parsed == {
        "port": 8765,
        "runtime_dir": "~/.local/share/robot",
        "owner_github_login": "robbie-sp",
        "repos": ["robbie-sp/robot"],
        "max_sessions": 2,
        "github_sweep_minutes": 10,
        "session_timeout_minutes": 120,
        "validate_max_rounds": 2,
        "merge_method": "squash",
        "pi_args": [],
    }
    Config.model_validate(parsed)


def test_install_script_syncs_exactly_as_restart_does() -> None:
    restart_source = (REPO_ROOT / "platform/core/client/restart.py").read_text()
    assert (
        'subprocess.run(["uv", "sync", "--frozen"], cwd=checkout_dir, check=True)'
        in restart_source
    )
    assert "\nuv sync --frozen\n" in INSTALL_SCRIPT.read_text()


def test_install_script_covers_every_install_step() -> None:
    script = INSTALL_SCRIPT.read_text()
    for expected in (
        "https://github.com/robbie-sp/robot.git",
        "uv sync --frozen",
        "npm ci",
        "npm run build",
        "systemctl --user daemon-reload",
        "systemctl --user enable robot-core",
        "loginctl enable-linger",
    ):
        assert expected in script


def test_install_script_checks_credentials_and_restarts_on_rerun() -> None:
    script = INSTALL_SCRIPT.read_text()
    for expected in (
        "gh auth status",
        "gh auth setup-git",
        '"$HOME/.pi"',
        "run pi once to log in",
        "pull --ff-only",
        "systemctl --user restart robot-core",
        "systemd-run --user --wait --pipe --quiet gh auth status",
        "GH_TOKEN=<token>",
    ):
        assert expected in script
    assert "enable --now" not in script


def test_install_script_sed_renders_discovered_uv_path() -> None:
    script = INSTALL_SCRIPT.read_text()
    match = re.search(r'sed "(s\|\^ExecStart=[^"]*)"', script)
    assert match, "install.sh has no ExecStart sed expression"
    expression = match.group(1).replace("$uv_bin", "/opt/tools/bin/uv")
    result = subprocess.run(
        ["sed", expression, str(UNIT_PATH)],
        capture_output=True,
        text=True,
        check=True,
    )
    rendered = configparser.ConfigParser(interpolation=None, strict=False)
    rendered.optionxform = str  # type: ignore[assignment,method-assign]
    rendered.read_string(result.stdout)
    assert (
        rendered["Service"]["ExecStart"]
        == "/opt/tools/bin/uv run --frozen python -m core"
    )
