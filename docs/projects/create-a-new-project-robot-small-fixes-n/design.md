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

## Task 2: Owner's PR comments reach the execute Step that answers 'Request changes'

### Plan

1. Check the roadmap first. `docs/roadmap/development-app.md` Task 2 covers check results and reading PR items for the GitHub reader. It does not cover this race, which is a Manager gate action, so the fix stays here and the roadmap is not edited.
2. In `apps/development/development/manager/github.py`:
   - Add `ingest_pr_comments(manager, db, task)`. It reads the Task's PR with `read_pr(services.github, repo, number)` and keeps only items whose `kind` is in `COMMENT_KINDS`. It records them with Core's `record_items`, as the sweep does, in one `ItemBatch(app, project_id, task_id, items)`. `record_items` skips anything already known by `external_id`, so a later poll cannot duplicate them. A `GitHubError` is logged and swallowed, and the owner's answer goes on with what is already ingested.
   - Give `execute_with_comments` an optional `feedback` keyword and a way to start even when there are no comments. Split it into a helper that returns the unhandled comment items and a helper that starts execute with `StepInput(feedback=..., comments=...)` and then marks those items handled. Its current callers keep their behaviour: `feedback=None`, and no Step when there are no items.
3. Export `record_items` from `core.sources` (`platform/core/sources/__init__.py`) if the import is not already public.
4. In `_request_changes` (`gates.py`), for `PrMergeRequested`: unblock the Task, call `ingest_pr_comments`, then call the shared start with the owner's text. It always starts execute, with every unhandled comment item on the Task, and marks them handled. Plan-gate changes are unchanged.
5. Tests, in `apps/development/tests/manager/test_mgr_tasks.py`, using the `dev` fixture and its fake GitHub:
   - **Review before answer.** Reach the merge gate. Add a review to the fake PR without sweeping. Answer `request_changes` with "Fix", then `dev.drive()`. The latest execute Step's input has `feedback="Fix"` and the review in `comments`. The item row is `handled`.
   - **No redundant round.** Continue that run: finish execute, then validate with a pass. Assert no second execute Step is started and the Task goes straight to a `PrMergeRequested` gate. Then run the sweep and assert the review is not ingested twice.
   - **Comment during execute.** After the answer, with execute pending or active, add a different comment and sweep. It stays unhandled while execute runs, and after validate passes a second execute starts with only that comment (today's behaviour).
   - **Already ingested.** If the sweep has already taken the review, the answer includes it once.
   - **GitHub failure.** If the fake GitHub fails on reading, execute still starts with the typed feedback only.
   - The existing `test_request_changes_on_pr_reruns_execute` must still pass; its input is `StepInput(feedback="Fix")` because there are no comments.
6. Run `platform/check`.

### Design

- **Cause.** `_request_changes` starts execute with only `StepInput(feedback=...)`. It never looks at the Task's items, and the items table only fills when the GitHub reader polls. A review posted just before the answer is not in the table, so execute starts with no comments. The poll then ingests it, it goes unhandled, and `validate_done` finds it and runs another execute round (PR #18, Steps 910 and 987).
- **Read at the point of need, through the same ingestion path.** Reading the PR in the gate action and recording the result with `record_items` keeps one way for items to enter: dedupe by `external_id`, Core's trust levels and the self-echo marker all apply. The Manager does not build `CommentRef`s straight from GitHub. This keeps comments from different sources the same and makes the later poll a no-op for those items.
- **Why comment kinds only.** `read_pr` also emits `pr_merged` and `pr_closed` items. Recording one here would complete or abandon the Task as the owner's answer starts a Step. Leave state to the poll, which handles it with the normal ordering.
- **ItemArrived Facts from the ingest.** Recording appends `ItemArrived` Facts with `handled=False` in the payload, and `item_arrived` reacts to them later. By then execute is pending, so `_comment_arrived` finds a running Step and does nothing. The held merge is already withdrawn. Even with no Step running, `execute_with_comments` queries the rows, which are handled by then, and finds nothing. Tests cover this: after the drive there is exactly one execute Step.
- **Handled marking.** Items are marked handled through `ItemsMarkHandledRequested`, as in `execute_with_comments`, in the same action that starts the Step. A comment arriving after that is a new unhandled item. It waits while the Step runs and is picked up by `validate_done` before the next merge request, as today.
- **GitHub failure is not fatal.** The owner has already answered. Blocking on a GitHub error would swallow their feedback, so the error is logged and execute starts with the text and whatever is already ingested. If the review is missed, the poll catches it later and the old behaviour (one extra round) applies as the fallback.
- **Always start execute.** `execute_with_comments` today returns without starting when there are no items. Request changes must start execute either way, so the shared start takes the feedback and an empty comment list is allowed. The two callers that want "only if comments exist" keep that check.
- **Import cycle.** `development.github_reader` imports `development.manager.schedule`. If importing `read_pr` from `development.manager.github` makes a cycle, move `read_pr` and its helpers to a small module such as `development/pr_items.py`, imported by both. Do not import lazily.
- **Out of scope.** No change to polling frequency, the reader's `read` method, the Core sweep or the Note UI.

### As built

- The import cycle in the plan happened, so `read_pr` and `APP` moved to `development/pr_items.py`. `github_reader` re-imports them, so existing imports still work.
- `github.py` gained `ingest_pr_comments`, `start_execute(manager, db, task, feedback=None)` and a private `_unhandled_comments`. `execute_with_comments` now wraps them and still starts nothing when there are no comments.
- `_request_changes` calls `ingest_pr_comments`, then `start_execute`, for a held `PrMergeRequested`.
- `record_items` is now exported from `core.sources`.
- Tests are in `test_mgr_tasks.py`, covering each case in the plan.
