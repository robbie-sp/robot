import pytest

from core.work.sessions.harness.profile import (
    ProfileError,
    SkillNotFound,
    agents_file,
    skill_paths,
)


def test_skill_paths_resolves_names_in_order(tmp_path):
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "SKILL.md").write_text("x")

    assert skill_paths(tmp_path, ["b", "a"]) == [tmp_path / "b", tmp_path / "a"]
    assert skill_paths(tmp_path, []) == []


def test_unknown_skill_names_it_and_the_directory(tmp_path):
    (tmp_path / "empty").mkdir()

    with pytest.raises(SkillNotFound, match=f"'empty' not found in {tmp_path}"):
        skill_paths(tmp_path, ["empty"])


def test_agents_file(tmp_path):
    with pytest.raises(ProfileError, match=r"AGENTS\.md"):
        agents_file(tmp_path)
    (tmp_path / "AGENTS.md").write_text("x")
    assert agents_file(tmp_path) == tmp_path / "AGENTS.md"
