import json

import pytest

from e2e.harness import REPO, CoreUnderTest, e2e_config


@pytest.fixture
def start_core(tmp_path, fake_github, monkeypatch):
    """Return `start(scenario=None)`, which builds a `CoreUnderTest` to enter.

    Every call builds Core on the same runtime directory and fake GitHub, so a
    second call restarts Core. A scenario replaces the fake pi's script; its
    counters (`<scenario>.state`) carry over.
    """
    fake_github.create_repo(REPO, {"README.md": "demo\n"})
    config = e2e_config(tmp_path, fake_github)
    scenario_path = tmp_path / "scenario.json"
    monkeypatch.setenv("FAKE_PI_SCENARIO", str(scenario_path))

    def start(scenario=None):
        if scenario is not None:
            scenario_path.write_text(json.dumps(scenario))
        return CoreUnderTest(config, fake_github)

    return start
