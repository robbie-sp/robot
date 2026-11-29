## Task 1: Fix test_harness_normal_session leaking Session environment

### Plan

1. Reproduce: run `ROBOT_SESSION_ID=9 ROBOT_STEP_ID=9 uv run pytest platform/tests/sessions/test_harness.py::test_harness_normal_session` and confirm it fails on the `robot_env` assertion.
2. Add an autouse fixture to `platform/tests/conftest.py` that, for every test, deletes every environment variable starting with `ROBOT_` via `monkeypatch.delenv(name, raising=False)`.
3. Re-run the reproduction (must pass), then the same with the variables unset, then the whole of `platform/check` once in a normal shell and once with `ROBOT_SESSION_ID`, `ROBOT_STEP_ID`, `ROBOT_TASK_ID`, `ROBOT_STEP_KIND` and `ROBOT_OUTCOME_PATH` exported (as in a Session).
4. Add a small regression test in `platform/tests/test_environment.py`. It sets `ROBOT_SESSION_ID` with `os.environ` through a test that runs after the fixture; the simplest form is a test asserting that no `ROBOT_*` key is in `os.environ` at test start. Pair it with a check that a `monkeypatch.setenv("ROBOT_X", ...)` inside a test is still honoured and removed afterwards.
5. Check other tests for the same leak (see Design); fix any that fail under the Session-like environment.

Testing: the checks in step 3 are the test. No test depends on the outside environment.

### Design

- **Cause.** `run_pi` launches the fake pi with `os.environ | spec.env` (`core/work/sessions/harness/pi.py`). `tests/fakes/fake_pi.py` reports every `ROBOT_*` variable it sees in `robot_env`. The test asserts that equals exactly the three variables in `make_spec`, so inherited `ROBOT_SESSION_ID`/`ROBOT_STEP_ID` (set when `platform/check` runs inside a Session) break the equality.
- **Fix location: a shared autouse fixture, not the one test.** The production behaviour (inherit the parent environment, overlay the spec) is right and stays. The leak is a test-isolation problem that other tests could hit later, so the root `conftest.py` strips the whole `ROBOT_` prefix instead of a hard-coded list. A prefix wipe also covers future variables. `monkeypatch` restores the values afterwards, so nothing global changes.
- **Ordering.** The root fixture runs before test-local `monkeypatch.setenv` calls (for example `ROBOT_CORE_STATE` in `test_deploy.py`, and `write_scenario`'s `FAKE_PI_SCENARIO`, which does not match the prefix), so those still work.
- **Audit of other tests.** `grep` shows `ROBOT_` is read only in `fake_pi.py` and `core/work/sessions/runner.py`. `test_runner.py` builds expected env dicts from the runner's own values, so it is unaffected, but the fixture covers it either way. `test_deploy.py` only sets `ROBOT_CORE_STATE` via monkeypatch. Other `os.environ` reads in `core` are only the `pi.py` and `gh_cli.py` env merges. The audit is confirmed empirically by step 3's Session-like run; anything that still fails there gets the same treatment.
- **As built.** Autouse `_hermetic_robot_env` in `platform/tests/conftest.py`; regression tests in `platform/tests/test_environment.py`. `platform/check` passes inside a Session and with the variables unset; no other test needed changes.
- **Out of scope.** No changes to `core`, the fake pi or `platform/check`.
