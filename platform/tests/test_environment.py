import os


def test_no_robot_variables_inherited():
    assert [n for n in os.environ if n.startswith("ROBOT_")] == []


def test_monkeypatch_setenv_still_honoured(monkeypatch):
    monkeypatch.setenv("ROBOT_X", "1")
    assert os.environ["ROBOT_X"] == "1"


def test_monkeypatch_setenv_removed_afterwards():
    assert "ROBOT_X" not in os.environ
