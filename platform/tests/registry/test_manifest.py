from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError
from sqlalchemy import select

from core.db import transaction
from core.policy import (
    AutonomyRow,
    PolicyRefused,
    TrustThresholdRow,
    level,
    set_level,
    threshold,
)
from core.registry import AppRow, Manifest, import_object, install, load_manifests

REPO = Path(__file__).resolve().parents[3]


def development() -> Manifest:
    return load_manifests(REPO / "apps")[0]


def manifest_data() -> dict:
    return yaml.safe_load((REPO / "apps/development/manifest.yaml").read_text())


def test_development_manifest_valid():
    m = development()
    assert m.name == "development"
    assert m.runtime == "development.app:Development"
    assert m.front_door is False
    assert m.project_steps == ["design", "plan", "validate", "manage"]
    assert m.project_gates == {
        "design": "accept_project_design",
        "validate": "accept_project",
    }
    assert m.tasks_need_project is True
    assert m.policy_defaults["accept_project_design"] == "always_ask"
    assert m.policy_defaults["accept_project"] == "always_ask"
    assert m.gates == [
        "accept_project",
        "change_project_plan",
        "accept_project_design",
        "accept_task_design",
        "accept_task_plan",
        "merge_pr",
        "merge_platform_pr",
    ]
    assert m.task_types["build"].steps == [
        "design",
        "plan",
        "execute",
        "validate",
        "spike",
    ]
    assert m.task_types["build"].gates == {
        "design": "accept_task_design",
        "plan": "accept_task_plan",
    }
    assert m.policy_defaults["accept_task_design"] == "always_ask"
    assert m.task_types["project_review"].gates == {}
    assert m.task_types["project_review"].steps == ["review", "execute", "validate"]
    assert m.task_types["project_review"].verification_cost == "high"
    assert m.task_types["build"].on_failure == "retry_once_then_block"
    assert m.capabilities.consumed.tools == ["github"]
    assert m.capabilities.consumed.channels == ["github"]


def test_load_manifests_reads_every_app_directory(tmp_path):
    for name in ("b", "a"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "manifest.yaml").write_text(
            yaml.safe_dump(manifest_data() | {"name": name})
        )
    (tmp_path / "not-an-app").mkdir()
    assert [m.name for m in load_manifests(tmp_path)] == ["a", "b"]


def test_policy_defaults_must_match_gates():
    data = manifest_data()
    del data["policy_defaults"]["merge_pr"]
    with pytest.raises(ValidationError, match="policy_defaults"):
        Manifest.model_validate(data)


def test_task_type_gates_must_be_declared():
    data = manifest_data()
    data["task_types"]["build"]["gates"] = {"plan": "accept_anything"}
    with pytest.raises(ValidationError, match="accept_anything"):
        Manifest.model_validate(data)


def test_import_object():
    assert import_object("pathlib:Path") is Path
    with pytest.raises(ModuleNotFoundError):
        import_object("no_such_module:Thing")
    with pytest.raises(AttributeError):
        import_object("pathlib:NoSuchThing")


def test_install_inserts_app_and_seeds_policy(engine):
    m = development()
    with transaction(engine) as db:
        install(db, m)
    with transaction(engine) as db:
        app = db.get_one(AppRow, "development")
        assert app.lifecycle == "live"
        assert app.manifest_hash
        assert len(db.scalars(select(AutonomyRow)).all()) == 7


def test_install_seeds_once(engine):
    m = development()
    with transaction(engine) as db:
        install(db, m)
        db.get_one(AutonomyRow, ("development", "merge_pr")).level = "act_silently"
    with transaction(engine) as db:
        install(db, m)
        assert level(db, "development", "merge_pr") == "act_silently"


def test_install_again_updates_only_the_hash(engine):
    m = development()
    with transaction(engine) as db:
        install(db, m)
        app = db.get_one(AppRow, "development")
        app.manifest_hash = "stale"
        app.lifecycle = "paused"
    with transaction(engine) as db:
        install(db, m)
        app = db.get_one(AppRow, "development")
        assert app.manifest_hash != "stale"
        assert app.lifecycle == "paused"


def test_platform_gate_pinned_after_install(engine):
    with transaction(engine) as db:
        install(db, development())
    with transaction(engine) as db:
        row = db.get_one(AutonomyRow, ("development", "merge_platform_pr"))
        assert row.pinned is True
        assert row.level == "always_ask"
        with pytest.raises(PolicyRefused):
            set_level(db, "development", "merge_platform_pr", "act_silently")


def test_install_seeds_gates_added_to_the_manifest_later(engine):
    m = development()
    with transaction(engine) as db:
        install(db, m)
        db.get_one(AutonomyRow, ("development", "merge_pr")).level = "act_silently"
    data = manifest_data()
    data["gates"].append("deploy_docs")
    data["policy_defaults"]["deploy_docs"] = "always_ask"
    with transaction(engine) as db:
        install(db, Manifest.model_validate(data))
        assert level(db, "development", "deploy_docs") == "always_ask"
        assert level(db, "development", "merge_pr") == "act_silently"


def test_noticeboard_manifest_valid():
    m = load_manifests(REPO / "apps")[1]
    assert m.name == "noticeboard"
    assert m.runtime == "noticeboard.app:Noticeboard"
    assert m.front_door is True
    assert m.task_types == {}
    assert m.project_steps == []
    assert m.gates == []
    assert m.policy_defaults == {}


def with_build(**fields) -> dict:
    data = manifest_data()
    data["task_types"]["build"] |= fields
    return data


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"steps": []}, "has no steps"),
        ({"steps": ["plan", "execute", "plan"]}, "repeats steps"),
        ({"gates": {"review": "accept_task_plan"}}, "gates kinds not in its steps"),
    ],
)
def test_manifest_rejects_inconsistent_steps_and_gates(fields, message):
    with pytest.raises(ValidationError, match=message):
        Manifest.model_validate(with_build(**fields))


def test_project_gates_and_tasks_need_project_default_off():
    data = manifest_data()
    del data["project_gates"], data["tasks_need_project"]
    m = Manifest.model_validate(data)
    assert (m.project_gates, m.tasks_need_project) == ({}, False)


@pytest.mark.parametrize(
    ("project_gates", "message"),
    [
        ({"review": "accept_project_design"}, "kinds not in project_steps"),
        ({"design": "nope"}, "gates not in gates"),
    ],
)
def test_manifest_rejects_inconsistent_project_gates(project_gates, message):
    data = manifest_data() | {"project_gates": project_gates}
    with pytest.raises(ValidationError, match=message):
        Manifest.model_validate(data)


def test_every_installed_manifest_has_consistent_steps_and_gates():
    manifests = load_manifests(REPO / "apps")
    assert {m.name for m in manifests} >= {"development", "noticeboard"}
    for manifest in manifests:
        for spec in manifest.task_types.values():
            assert spec.steps
            assert set(spec.gates) <= set(spec.steps)


def trigger(**fields):
    return {
        "name": "t",
        "kind": "on_request",
        "action": {
            "create_task": {"task_type": "build", "title": "t", "description": "d"}
        },
    } | fields


def test_triggers_default_to_none_and_the_real_manifests_load():
    assert development().triggers == []
    assert all(m.triggers == [] for m in load_manifests(REPO / "apps"))


def test_manifest_triggers_are_validated():
    data = manifest_data() | {
        "triggers": [trigger(), trigger(name="e", kind="event", fact="ItemArrived")]
    }
    assert [t.name for t in Manifest.model_validate(data).triggers] == ["t", "e"]


@pytest.mark.parametrize(
    ("triggers", "message"),
    [
        ([trigger(), trigger()], "repeat names"),
        (
            [
                trigger(
                    action={
                        "create_task": {
                            "task_type": "nope",
                            "title": "t",
                            "description": "d",
                        }
                    }
                )
            ],
            "Task type 'nope'",
        ),
        (
            [
                trigger(
                    kind="event",
                    fact="ItemArrived",
                    action={"start_step": {"kind": "nope"}},
                )
            ],
            "Step kind 'nope'",
        ),
        ([trigger(kind="schedule")], "exactly one"),
        ([trigger(action={"start_step": {"kind": "plan"}})], "only an event"),
    ],
)
def test_invalid_manifest_triggers_are_rejected(triggers, message):
    with pytest.raises(ValidationError, match=message):
        Manifest.model_validate(manifest_data() | {"triggers": triggers})


def test_trust_threshold_defaults_to_internal():
    m = development()
    assert m.trust_threshold == "internal"
    assert all(t.trust_threshold is None for t in m.task_types.values())


def test_trust_threshold_parses_on_manifest_and_task_type():
    data = manifest_data()
    data["trust_threshold"] = "trusted"
    data["task_types"]["build"]["trust_threshold"] = "unknown"
    m = Manifest.model_validate(data)
    assert m.trust_threshold == "trusted"
    assert m.task_types["build"].trust_threshold == "unknown"


def test_trust_threshold_must_be_a_level():
    data = manifest_data()
    data["trust_threshold"] = "friendly"
    with pytest.raises(ValidationError):
        Manifest.model_validate(data)
    data = manifest_data()
    data["task_types"]["build"]["trust_threshold"] = "friendly"
    with pytest.raises(ValidationError):
        Manifest.model_validate(data)


def test_install_seeds_trust_thresholds_and_keeps_the_owners_changes(engine):
    data = manifest_data()
    data["trust_threshold"] = "trusted"
    data["task_types"]["build"]["trust_threshold"] = "unknown"
    m = Manifest.model_validate(data)
    with transaction(engine) as db:
        install(db, m)
        assert threshold(db, "development") == "trusted"
        assert threshold(db, "development", "build") == "unknown"
        assert threshold(db, "development", "project_review") == "trusted"
        db.get_one(TrustThresholdRow, ("development", "")).level = "internal"
    data["task_types"]["project_review"]["trust_threshold"] = "unknown"
    with transaction(engine) as db:
        install(db, Manifest.model_validate(data))
        assert threshold(db, "development") == "internal"
        assert threshold(db, "development", "project_review") == "unknown"


def test_install_without_a_declaration_seeds_internal(engine):
    with transaction(engine) as db:
        install(db, development())
        row = db.get_one(TrustThresholdRow, ("development", ""))
        assert row.level == "internal"
