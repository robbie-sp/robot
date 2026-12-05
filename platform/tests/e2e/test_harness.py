from development import steps
from e2e.harness import missing_extensions


def test_missing_extensions_names_each_uninstalled_step_extension(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(steps, "EXTENSIONS_DIR", tmp_path)
    monkeypatch.setattr(steps, "STEP_EXTENSIONS", {"validate": ["a"], "review": ["a"]})
    assert missing_extensions() == [tmp_path / "a"]


def test_missing_extensions_is_empty_once_they_are_installed(tmp_path, monkeypatch):
    (tmp_path / "a").mkdir()
    monkeypatch.setattr(steps, "EXTENSIONS_DIR", tmp_path)
    monkeypatch.setattr(steps, "STEP_EXTENSIONS", {"validate": ["a"]})
    assert missing_extensions() == []
