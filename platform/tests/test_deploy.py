import configparser
import json
import os
import pwd
import re
import shutil
import stat
import subprocess
import tomllib
from pathlib import Path

from checkout_support import commit, git, isolate_git, write_shim

from core.client import restart
from core.config import DEFAULT_APPS_DIR, REPO_ROOT, Config, load_config
from core.registry import load_apps
from core.work.sessions.environment import session_environment

DEPLOY_DIR = REPO_ROOT / "deploy"
UNIT_PATH = DEPLOY_DIR / "robot-core.service"
INSTALL_SCRIPT = DEPLOY_DIR / "install.sh"
UPDATE_SCRIPT = DEPLOY_DIR / "update.sh"
ROLLBACK_SCRIPT = DEPLOY_DIR / "rollback.sh"
ROLLBACK_SERVICE_PATH = DEPLOY_DIR / "robot-core-rollback.service"
BACKUP_SERVICE_PATH = DEPLOY_DIR / "robot-core-backup.service"
BACKUP_TIMER_PATH = DEPLOY_DIR / "robot-core-backup.timer"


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


def test_sessions_get_the_units_path() -> None:
    home = pwd.getpwuid(os.getuid()).pw_dir
    unit_path = _parse_unit(UNIT_PATH)["Service"]["Environment"].replace("%h", home)
    assert f"PATH={session_environment(Config(), {})['PATH']}" == unit_path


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


CONFIG_SETTING = re.compile(r"# (\[apps\.\w+\]|\w+ = .*)")
UNSET_BY_DEFAULT = {"backup_dir", "pi_model"}


def install_config() -> str:
    script = INSTALL_SCRIPT.read_text()
    match = re.search(r"<<'CONFIG_EOF'\n(.*?)\nCONFIG_EOF\n", script, re.DOTALL)
    assert match, "install.sh has no CONFIG_EOF heredoc"
    return match.group(1)


def test_install_config_is_all_comments_and_loads(tmp_path) -> None:
    text = install_config()
    assert all(line == "" or line.startswith("#") for line in text.splitlines())
    path = tmp_path / "config.toml"
    path.write_text(text)
    assert load_config(path) == Config()

    # Uncommenting every setting line gives each setting at its default.
    lines = [CONFIG_SETTING.fullmatch(line) for line in text.splitlines()]
    settings = [match.group(1) for match in lines if match]
    uncommented = tomllib.loads("\n".join(settings))
    config = Config.model_validate(uncommented)
    assert sorted(set(uncommented) - {"apps"}) == sorted(
        set(Config.model_fields) - {"apps"}
    )
    expected = Config().model_dump() | {
        "apps_dir": Path("~/robot-core/apps").expanduser()
    }
    for key in set(Config.model_fields) - UNSET_BY_DEFAULT - {"apps"}:
        assert getattr(config, key) == expected[key], key
    # The apps installed in this repo, as `apps_dir` names them in the checkout.
    apps = load_apps(config.model_copy(update={"apps_dir": DEFAULT_APPS_DIR}))
    assert sorted(uncommented["apps"]) == sorted(apps)
    for name, installed in apps.items():
        model = installed.runtime.config_model
        assert set(uncommented["apps"][name]) == set(model.model_fields), name
        assert model.model_validate(uncommented["apps"][name]) == model(), name


def test_install_creates_config_readable_by_its_owner_only(
    tmp_path, monkeypatch
) -> None:
    home = tmp_path / "home"
    (home / ".pi").mkdir(parents=True)
    checkout = home / "robot-core"
    (checkout / ".git").mkdir(parents=True)
    write_shim(checkout / "deploy", "update.sh", "true")
    for unit in (
        UNIT_PATH,
        BACKUP_SERVICE_PATH,
        BACKUP_TIMER_PATH,
        ROLLBACK_SERVICE_PATH,
    ):
        shutil.copy(unit, checkout / "deploy")
    # So nothing reaches GitHub or the real user manager.
    bin_dir = tmp_path / "bin"
    for tool in ("gh", "uv", "systemctl", "systemd-run"):
        write_shim(bin_dir, tool, "true")
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USER", "owner")
    config = home / ".config" / "robot" / "config.toml"

    def install() -> None:
        result = subprocess.run(
            [str(INSTALL_SCRIPT)],
            capture_output=True,
            text=True,
            check=False,
            umask=0o022,
        )
        assert result.returncode == 0, result.stderr

    install()

    assert stat.S_IMODE(config.stat().st_mode) == 0o600
    assert load_config(config) == Config()
    config.write_text("port = 9000\n")
    config.chmod(0o644)

    install()

    assert config.read_text() == "port = 9000\n"
    assert stat.S_IMODE(config.stat().st_mode) == 0o644


def test_install_and_restart_share_update_script() -> None:
    script = INSTALL_SCRIPT.read_text()
    assert '"$CHECKOUT/deploy/update.sh" "$CHECKOUT"' in script
    for duplicated in ("uv sync", "npm ci", "npm run build", "pull --ff-only"):
        assert duplicated not in script
    assert restart.UPDATE_SCRIPT == UPDATE_SCRIPT
    restart_source = (REPO_ROOT / "platform/core/client/restart.py").read_text()
    for duplicated in ('"pull"', '"npm"', '"ci"'):
        assert duplicated not in restart_source


def test_update_and_rollback_scripts_are_valid_executable_bash() -> None:
    for script in (UPDATE_SCRIPT, ROLLBACK_SCRIPT):
        result = subprocess.run(
            ["bash", "-n", str(script)], capture_output=True, text=True, check=False
        )
        assert result.returncode == 0, result.stderr
        assert script.stat().st_mode & 0o111


def test_update_script_covers_every_update_step() -> None:
    script = UPDATE_SCRIPT.read_text()
    for expected in (
        'git -C "$checkout" pull --ff-only',
        "uv sync --frozen",
        "npm ci",
        "npm run build -- --outDir",
        "--emptyOutDir",
    ):
        assert expected in script


def test_install_script_covers_every_install_step() -> None:
    script = INSTALL_SCRIPT.read_text()
    for expected in (
        "https://github.com/robbie-sp/robot.git",
        "deploy/update.sh",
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
        "systemctl --user restart robot-core",
        "systemd-run --user --wait --pipe --quiet gh auth status",
        "GH_TOKEN=<token>",
    ):
        assert expected in script
    assert not re.search(r"enable --now robot-core(?!-)", script)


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


def test_backup_timer_runs_daily_and_catches_up() -> None:
    timer = _parse_unit(BACKUP_TIMER_PATH)
    assert timer["Timer"]["OnCalendar"] == "daily"
    assert timer["Timer"]["Persistent"] == "true"
    assert timer["Install"]["WantedBy"] == "timers.target"


def test_backup_service_runs_core_backup_from_the_checkout() -> None:
    service = _parse_unit(BACKUP_SERVICE_PATH)["Service"]
    assert service["Type"] == "oneshot"
    assert service["ExecStart"] == "%h/.local/bin/uv run --frozen python -m core backup"
    assert service["WorkingDirectory"] == "%h/robot-core"
    assert service["EnvironmentFile"] == "-%h/.config/robot/env"


def test_install_enables_backup_timer() -> None:
    script = INSTALL_SCRIPT.read_text()
    assert "systemctl --user enable --now robot-core-backup.timer" in script
    assert "robot-core-backup.service" in script
    assert "robot-core-backup.timer" in script


def test_install_script_sed_renders_uv_path_in_backup_service() -> None:
    script = INSTALL_SCRIPT.read_text()
    match = re.search(r'sed "(s\|\^ExecStart=[^"]*)"', script)
    assert match, "install.sh has no ExecStart sed expression"
    expression = match.group(1).replace("$uv_bin", "/opt/tools/bin/uv")
    result = subprocess.run(
        ["sed", expression, str(BACKUP_SERVICE_PATH)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "ExecStart=/opt/tools/bin/uv run --frozen python -m core backup" in (
        result.stdout
    )


def test_unit_rolls_back_when_it_keeps_failing_to_start() -> None:
    unit = _parse_unit(UNIT_PATH)["Unit"]
    assert unit["StartLimitIntervalSec"] == "120"
    assert unit["StartLimitBurst"] == "5"
    assert unit["OnFailure"] == "robot-core-rollback.service"


def test_unit_counts_the_restart_exit_as_success_and_restarts_directly() -> None:
    service = _parse_unit(UNIT_PATH)["Service"]
    assert service["SuccessExitStatus"] == str(restart.RESTART_EXIT_CODE)
    assert service["RestartMode"] == "direct"


def test_install_resets_a_failed_unit_before_restarting_it() -> None:
    script = INSTALL_SCRIPT.read_text()
    reset = script.index("systemctl --user reset-failed robot-core || true")
    assert reset < script.index("systemctl --user restart robot-core")


def test_ui_build_leftovers_are_gitignored() -> None:
    for path in ("platform/ui/.dist-previous", "platform/ui/.dist-build-a1b2"):
        result = subprocess.run(
            ["git", "check-ignore", "-q", path], cwd=REPO_ROOT, check=False
        )
        assert result.returncode == 0, path


def test_rollback_service_runs_rollback_on_the_checkout() -> None:
    service = _parse_unit(ROLLBACK_SERVICE_PATH)["Service"]
    assert service["Type"] == "oneshot"
    assert service["ExecStart"] == "%h/robot-core/deploy/rollback.sh %h/robot-core"
    assert service["Environment"] == (
        "PATH=%h/.local/bin:%h/.npm-global/bin:/usr/local/bin:/usr/bin:/bin"
    )


def test_install_installs_the_rollback_unit() -> None:
    assert "robot-core-rollback.service" in INSTALL_SCRIPT.read_text()


UI_NPM_SHIM = """
echo "npm $*" >> "$SHIM_LOG"
if [ "$1" = run ]; then
    out=""
    while [ $# -gt 0 ]; do
        if [ "$1" = --outDir ]; then out="$2"; fi
        shift
    done
    [ -d "$out" ]
    echo new > "$out/index.html"
    [ -z "${FAIL_BUILD:-}" ]
fi
"""


def make_update_checkout(tmp_path, monkeypatch):
    """A clone of an origin repo, serving an old UI, with `uv` and `npm` shimmed.

    Returns the checkout and origin's new commit, which the clone lacks.
    """
    isolate_git(monkeypatch, tmp_path)
    origin = tmp_path / "origin"
    origin.mkdir()
    git(origin, "init", "-q")
    commit(
        origin,
        {
            "platform/ui/package.json": "{}\n",
            "apps/development/extensions/package.json": "{}\n",
        },
        "old",
    )
    checkout = tmp_path / "checkout"
    git(tmp_path, "clone", "-q", str(origin), str(checkout))
    ui = checkout / "platform" / "ui"
    (ui / "dist").mkdir()
    (ui / "dist" / "index.html").write_text("old\n")
    new = commit(origin, {"core.py": "new\n"}, "new")
    bin_dir = tmp_path / "bin"
    write_shim(bin_dir, "uv", 'echo "uv $*" >> "$SHIM_LOG"')
    write_shim(bin_dir, "npm", UI_NPM_SHIM)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    monkeypatch.setenv("SHIM_LOG", str(tmp_path / "shims.log"))
    return checkout, new


def run_script(script, checkout):
    return subprocess.run(
        [str(script), str(checkout)], capture_output=True, text=True, check=False
    )


def shim_log(tmp_path):
    log = tmp_path / "shims.log"
    return log.read_text().splitlines() if log.exists() else []


def test_update_script_pulls_syncs_and_swaps_in_the_built_ui(tmp_path, monkeypatch):
    checkout, new = make_update_checkout(tmp_path, monkeypatch)
    ui = checkout / "platform" / "ui"
    (ui / ".dist-previous").mkdir()
    (ui / ".dist-previous" / "index.html").write_text("stale\n")

    result = run_script(UPDATE_SCRIPT, checkout)

    assert result.returncode == 0, result.stderr
    assert git(checkout, "rev-parse", "HEAD") == new
    assert (ui / "dist" / "index.html").read_text() == "new\n"
    assert (ui / ".dist-previous" / "index.html").read_text() == "old\n"
    assert sorted(p.name for p in ui.iterdir()) == [
        ".dist-previous",
        "dist",
        "package.json",
    ]
    log = shim_log(tmp_path)
    # The UI's dependencies, then the pinned pi extensions, then the UI build.
    assert log[:3] == ["uv sync --frozen", "npm ci", "npm ci"]
    assert log[3].startswith("npm run build -- --outDir .dist-build-")
    assert log[3].endswith(" --emptyOutDir")


def test_update_script_failed_build_keeps_the_served_ui(tmp_path, monkeypatch):
    checkout, _new = make_update_checkout(tmp_path, monkeypatch)
    ui = checkout / "platform" / "ui"
    (ui / ".dist-previous").mkdir()
    monkeypatch.setenv("FAIL_BUILD", "1")

    result = run_script(UPDATE_SCRIPT, checkout)

    assert result.returncode != 0
    assert (ui / "dist" / "index.html").read_text() == "old\n"
    assert sorted(p.name for p in ui.iterdir()) == ["dist", "package.json"]


# `systemctl show` prints robot-core's ActiveState: `$ROBOT_CORE_STATE`.
SYSTEMCTL_SHIM = """
echo "systemctl $*" >> "$SHIM_LOG"
if [ "$2" = show ]; then echo "$ROBOT_CORE_STATE"; fi
"""
SHOW_STATE = "systemctl --user show -p ActiveState --value robot-core"


def make_rollback_setup(tmp_path, monkeypatch, runtime=None):
    """A checkout at a bad commit after its last good one, and a home with stubs.

    Returns the checkout, the good commit, the bad commit and the runtime dir
    (`runtime`, else the default one under the test's home).
    """
    isolate_git(monkeypatch, tmp_path)
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    git(checkout, "init", "-q")
    good = commit(checkout, {"core.py": "good\n"}, "good")
    bad = commit(checkout, {"core.py": "bad\n"}, "bad")
    home = tmp_path / "home"
    runtime = runtime or home / ".local" / "share" / "robot"
    runtime.mkdir(parents=True)
    bin_dir = tmp_path / "bin"
    write_shim(bin_dir, "uv", 'echo "uv $*" >> "$SHIM_LOG"')
    write_shim(bin_dir, "systemctl", SYSTEMCTL_SHIM)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    monkeypatch.setenv("SHIM_LOG", str(tmp_path / "shims.log"))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("ROBOT_CORE_STATE", "failed")
    return checkout, good, bad, runtime


def write_last_good(runtime, commit_sha, heads, mtime):
    last_good = runtime / "last-good.json"
    last_good.write_text(json.dumps({"commit": commit_sha, "heads": heads}))
    os.utime(last_good, (mtime, mtime))


def test_rollback_restores_last_good(tmp_path, monkeypatch):
    checkout, good, _bad, runtime = make_rollback_setup(tmp_path, monkeypatch)
    write_last_good(runtime, good, ["a1", "b2"], mtime=1_000_000)
    (runtime / "core.db").write_text("migrated")
    (runtime / "core.db-wal").write_text("migrated wal")
    (runtime / "core.db.pre-a1+b2").write_text("before the migration")
    ui = checkout / "platform" / "ui"
    (ui / "dist").mkdir(parents=True)
    (ui / "dist" / "index.html").write_text("bad\n")
    (ui / ".dist-previous").mkdir()
    (ui / ".dist-previous" / "index.html").write_text("good\n")

    result = run_script(ROLLBACK_SCRIPT, checkout)

    assert result.returncode == 0, result.stderr
    assert git(checkout, "rev-parse", "HEAD") == good
    assert (checkout / "core.py").read_text() == "good\n"
    assert (runtime / "core.db").read_text() == "before the migration"
    assert not (runtime / "core.db-wal").exists()
    set_aside = sorted(
        p.name.split(".rolled-back-")[0]
        for p in runtime.iterdir()
        if ".rolled-back-" in p.name
    )
    assert set_aside == ["core.db", "core.db-wal"]
    assert (ui / "dist" / "index.html").read_text() == "good\n"
    assert not (ui / ".dist-previous").exists()
    assert shim_log(tmp_path) == [
        SHOW_STATE,
        "uv sync --frozen",
        "systemctl --user reset-failed robot-core",
        "systemctl --user start robot-core",
    ]


def test_rollback_records_what_it_rolled_back_for_core(tmp_path, monkeypatch):
    checkout, good, bad, runtime = make_rollback_setup(tmp_path, monkeypatch)
    write_last_good(runtime, good, ["a1"], mtime=1_000_000)

    result = run_script(ROLLBACK_SCRIPT, checkout)

    assert result.returncode == 0, result.stderr
    rolled_back = json.loads((runtime / "rolled-back.json").read_text())
    assert set(rolled_back) == {"from", "to", "at"}
    assert (rolled_back["from"], rolled_back["to"]) == (bad, good)
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", rolled_back["at"])


def test_rollback_does_nothing_unless_robot_core_has_failed(tmp_path, monkeypatch):
    checkout, good, bad, runtime = make_rollback_setup(tmp_path, monkeypatch)
    write_last_good(runtime, good, ["a1"], mtime=1_000_000)
    monkeypatch.setenv("ROBOT_CORE_STATE", "active")

    result = run_script(ROLLBACK_SCRIPT, checkout)

    assert result.returncode == 0, result.stderr
    assert "not failed" in result.stderr
    assert git(checkout, "rev-parse", "HEAD") == bad
    assert sorted(p.name for p in runtime.iterdir()) == ["last-good.json"]
    assert shim_log(tmp_path) == [SHOW_STATE]


def test_rollback_reads_a_custom_runtime_dir(tmp_path, monkeypatch):
    custom = tmp_path / "home" / "elsewhere"
    checkout, good, _bad, runtime = make_rollback_setup(tmp_path, monkeypatch, custom)
    config = tmp_path / "home" / ".config" / "robot" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text('port = 9000\nruntime_dir = "~/elsewhere"\n')
    write_last_good(runtime, good, ["a1"], mtime=1_000_000)
    (runtime / "core.db").write_text("migrated")
    (runtime / "core.db.pre-a1").write_text("before the migration")

    result = run_script(ROLLBACK_SCRIPT, checkout)

    assert result.returncode == 0, result.stderr
    assert git(checkout, "rev-parse", "HEAD") == good
    assert (runtime / "core.db").read_text() == "before the migration"


def test_rollback_keeps_the_database_when_its_copy_predates_last_good(
    tmp_path, monkeypatch
):
    checkout, good, _bad, runtime = make_rollback_setup(tmp_path, monkeypatch)
    (runtime / "core.db.pre-a1").write_text("long ago")
    os.utime(runtime / "core.db.pre-a1", (1_000_000, 1_000_000))
    write_last_good(runtime, good, ["a1"], mtime=2_000_000)
    (runtime / "core.db").write_text("current")

    result = run_script(ROLLBACK_SCRIPT, checkout)

    assert result.returncode == 0, result.stderr
    assert git(checkout, "rev-parse", "HEAD") == good
    assert (runtime / "core.db").read_text() == "current"
    assert (runtime / "core.db.pre-a1").read_text() == "long ago"
    assert shim_log(tmp_path)[-1] == "systemctl --user start robot-core"


def test_rollback_without_last_good_changes_nothing(tmp_path, monkeypatch):
    checkout, _good, bad, runtime = make_rollback_setup(tmp_path, monkeypatch)
    (runtime / "core.db").write_text("current")

    result = run_script(ROLLBACK_SCRIPT, checkout)

    assert result.returncode != 0
    assert "last-good.json" in result.stderr
    assert git(checkout, "rev-parse", "HEAD") == bad
    assert sorted(p.name for p in runtime.iterdir()) == ["core.db"]
    assert (runtime / "core.db").read_text() == "current"
    assert shim_log(tmp_path) == [SHOW_STATE]


def test_rollback_with_nothing_to_roll_back_does_not_restart(tmp_path, monkeypatch):
    checkout, _good, bad, runtime = make_rollback_setup(tmp_path, monkeypatch)
    write_last_good(runtime, bad, ["a1"], mtime=1_000_000)

    result = run_script(ROLLBACK_SCRIPT, checkout)

    assert result.returncode != 0
    assert "nothing to roll back" in result.stderr
    assert git(checkout, "rev-parse", "HEAD") == bad
    assert shim_log(tmp_path) == [SHOW_STATE]


def test_update_installs_the_pinned_pi_extensions() -> None:
    script = UPDATE_SCRIPT.read_text()
    assert 'extensions="$checkout/apps/development/extensions"' in script
    assert '(cd "$extensions" && npm ci)' in script
    # A checkout from before they existed still updates.
    assert 'if [ -d "$extensions" ]; then' in script


def test_the_pinned_pi_extensions_have_a_lockfile() -> None:
    extensions = REPO_ROOT / "apps" / "development" / "extensions"
    manifest = json.loads((extensions / "package.json").read_text())
    lock = json.loads((extensions / "package-lock.json").read_text())
    assert manifest["dependencies"]["pi-subagents"] == "0.90.0"
    assert lock["lockfileVersion"] >= 2
    assert lock["packages"]["node_modules/pi-subagents"]["version"] == "0.90.0"
