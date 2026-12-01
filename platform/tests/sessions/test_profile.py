import pytest

from core.work.sessions.harness.profile import (
    ExtensionNotFound,
    ProfileError,
    SkillNotFound,
    agents_file,
    check_extensions,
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


def test_check_extensions_accepts_a_file_or_a_directory(tmp_path):
    entry = tmp_path / "subagents.js"
    entry.write_text("x")
    package = tmp_path / "pi-subagents"
    package.mkdir()

    assert check_extensions([entry, package]) == [entry, package]
    assert check_extensions([]) == []


def test_missing_extension_names_it_and_the_path(tmp_path):
    missing = tmp_path / "node_modules" / "pi-subagents"

    with pytest.raises(
        ExtensionNotFound, match=f"'pi-subagents' not found at {missing}"
    ):
        check_extensions([missing])
