from pathlib import Path

import pytest
from pydantic import ValidationError

from core.config import Config, load_config


def test_defaults_when_file_missing(tmp_path):
    c = load_config(tmp_path / "none.toml")
    assert c.port == 8765
    assert c.max_sessions == 2
    assert c.github_sweep_minutes == 10
    assert c.merge_method == "squash"
    assert c.runtime_dir == Path("~/.local/share/robot").expanduser()


def test_file_overrides(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text('max_sessions = 1\n\n[apps.development]\nrepos = ["a/b"]\n')
    c = load_config(p)
    assert c.max_sessions == 1
    assert c.apps == {"development": {"repos": ["a/b"]}}


@pytest.mark.parametrize("method", ["merge", "rebase"])
def test_a_merge_method_other_than_squash_is_refused(tmp_path, method):
    p = tmp_path / "c.toml"
    p.write_text(f'merge_method = "{method}"\n')
    with pytest.raises(ValidationError, match="merge_method"):
        load_config(p)


def test_implementation_defaults(tmp_path):
    c = load_config(tmp_path / "none.toml")
    assert c.owner_github_login == "robbie-sp"
    assert c.apps == {}
    assert c.session_timeout_minutes == 120
    assert (c.trigger_tick_seconds, c.trigger_grace_seconds) == (30, 120)
    assert c.pi_args == [
        "--no-extensions",
        "--no-skills",
        "--no-prompt-templates",
        "--no-themes",
        "--no-context-files",
    ]
    assert c.pi_model == "anthropic/claude-sonnet-5-6"
    assert c.core_repo == "robbie-sp/robot"
    assert c.core_ref == "main"
    assert c.pi_command == ["pi"]
    assert c.session_env == {}
    assert c.gh_bin == "gh"
    assert c.gh_timeout_s == 120
    assert c.git_timeout_s == 600
    assert c.git_remote_template == "https://github.com/{repo}.git"
    assert c.git_user_name == "robot"
    assert c.git_user_email == "13321909+robbie-sp@users.noreply.github.com"
    assert c.backup_dir is None
    assert c.backup_keep_days == 14
    assert c.apps_dir == Path(__file__).resolve().parents[2] / "apps"
    assert c.checkout_dir == Path("~/robot-core").expanduser()


def test_tilde_expanded_in_file(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text('runtime_dir = "~/x"\napps_dir = "~/a"\ncheckout_dir = "~/c"\n')
    c = load_config(p)
    assert c.runtime_dir == Path.home() / "x"
    assert c.apps_dir == Path.home() / "a"
    assert c.checkout_dir == Path.home() / "c"


def test_config_rejects_unknown_key():
    with pytest.raises(ValidationError, match="pi_arg"):
        Config.model_validate({"pi_arg": []})


def test_config_rejects_a_session_env_value_that_is_not_a_string():
    with pytest.raises(ValidationError, match="valid string"):
        Config.model_validate({"session_env": {"A": 1}})
