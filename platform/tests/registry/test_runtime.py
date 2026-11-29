from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from core.config import Config
from core.registry import Manifest, NoteField, front_door_of, load_apps

REPO = Path(__file__).resolve().parents[3]
FIXTURE_APPS = REPO / "platform/tests/fixture_apps"


def echo_manifest_data() -> dict:
    return yaml.safe_load((FIXTURE_APPS / "echo/manifest.yaml").read_text())


def write_app(apps_dir: Path, name: str, **fields) -> None:
    (apps_dir / name).mkdir(parents=True)
    (apps_dir / name / "manifest.yaml").write_text(
        yaml.safe_dump(echo_manifest_data() | {"name": name} | fields)
    )


def test_load_apps_validates_app_config():
    apps = load_apps(Config(apps={"development": {"repos": ["a/b"]}}))
    assert apps["development"].manifest.name == "development"
    assert apps["development"].runtime.owner_note_fields(apps) == [
        NoteField(name="repo", label="Repository", choices=["a/b"])
    ]


def test_load_apps_rejects_unknown_app_table():
    with pytest.raises(ValueError, match="nope"):
        load_apps(Config(apps={"nope": {}}))


def test_app_config_rejects_unknown_key():
    with pytest.raises(ValidationError):
        load_apps(Config(apps={"development": {"repo": []}}))


def test_manifest_rejects_unknown_key():
    with pytest.raises(ValidationError, match="extra_field"):
        Manifest.model_validate(echo_manifest_data() | {"extra_field": 1})


def test_load_apps_instantiates_the_echo_fixture():
    apps = load_apps(Config(apps_dir=FIXTURE_APPS))
    assert list(apps) == ["echo"]
    assert apps["echo"].manifest.task_types["chore"].steps == ["work"]
    assert apps["echo"].runtime.readers == []


def test_front_door_is_the_only_app():
    assert front_door_of(load_apps(Config(apps_dir=FIXTURE_APPS))) == "echo"


def test_front_door_is_the_marked_app(tmp_path):
    write_app(tmp_path, "a")
    write_app(tmp_path, "b", front_door=True)
    assert front_door_of(load_apps(Config(apps_dir=tmp_path))) == "b"


def test_two_marked_front_doors_rejected(tmp_path):
    write_app(tmp_path, "a", front_door=True)
    write_app(tmp_path, "b", front_door=True)
    with pytest.raises(ValueError, match="front door"):
        front_door_of(load_apps(Config(apps_dir=tmp_path)))


def test_several_apps_without_a_front_door_rejected(tmp_path):
    write_app(tmp_path, "a")
    write_app(tmp_path, "b")
    with pytest.raises(ValueError, match="front door"):
        front_door_of(load_apps(Config(apps_dir=tmp_path)))
