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

## Task 3: Validate judges a PR against the owner's direction, not only the plan

### Plan

1. In `apps/development/development/manager/tasks.py`, add `owner_direction(db, task)`. It returns the owner's `feedback` and `comments` that the Task's execute Steps answered since the last gate. Concretely: take the Task's Steps in order, drop everything up to and including the latest validate Step whose verdict was `pass` (or nothing if there is none), then read `StepInput` from each remaining execute Step. Feedback strings are joined with a blank line, oldest first. Comments are concatenated, de-duplicated by `item_id`. Findings, `merge_error`, `guidance` and `qa` are not carried.
2. In `task_step_done`, the `execute` case starts validate with `StepInput(feedback=..., comments=...)` from `owner_direction` instead of an empty `StepInput()`. No new `StepInput` field and no migration: `_input` in `context.py` already renders both, so validate sees them under "Input".
3. Rewrite `apps/development/development/prompts/validate.md`:
   - Step 1 reads the design section, the PR, and the `feedback` and `comments` in the input.
   - Add a section "The owner's direction is part of the spec" with the rule (see Design).
   - The criteria say "nothing unrelated slipped in" means unrelated to both the plan and the owner's direction.
   - Add "Owner direction beats the plan: say so". Where the two conflict, the `summary` states the conflict plainly, because the summary goes into the PR note. It is not a finding.
4. Edit `apps/development/development/prompts/execute.md` so it fits the rule. Say that an owner-requested change outside the plan is recorded in the design section's "As built". Say that a validation finding contradicting the owner's `feedback` or `comments` is not acted on: keep the owner's change and explain why in the summary.
5. Add a verification case for Development's checking, `apps/development/evals/validate-owner-direction/` (see Design), and a test that loads it.
6. Tests, using the existing `dev` fixture:
   - `test_mgr_tasks.py`, **owner comment beyond the plan reaches validate and passes**: get a Task to its merge gate (`task_at_merge_gate`). Add a review comment to the fake PR asking for a change the plan does not mention, such as "also ignore `.cache/`". Answer `request_changes` with "Please add this", then drive. Assert the new execute Step's input has the comment. Finish execute with a PR, then assert the pending validate Step's input has `feedback="Please add this"` and the same comment. Render its context with `render_context` and assert the comment text is in the "Input" section. Finish validate with `pass` and assert the Task reaches `PrMergeRequested` with no further execute Step.
   - **Direction survives a failed round**: after the above, finish validate with `fail` and one finding. Execute reruns with the findings. Finish it. Assert the next validate input still carries the owner's feedback and comment, and that it does not carry the finding.
   - **Direction resets at the gate**: after validate passes and the owner approves a second `request_changes` with different text, the next validate sees only the new feedback, not the first.
   - **Plain run unchanged**: a first execute, with no feedback, gives validate an empty input, as the existing tests expect.
   - `test_context.py`: `validate.md` carries the rule (assert key phrases: `owner`, `feedback`, `comments`, `part of the spec`, `never` with `undo`, `design section`); `execute.md` carries its addition.
   - `test_validate_owner_direction_case.py` (new): loads the case, checks required fields, replays its sequence through `dev` and the context renderer, and asserts what the case expects (see Design).
7. Run `platform/check`.

### Design

- **Cause.** Validate starts with `StepInput()` and reads only the plan and design section. When execute adds what the owner asked for, validate sees a change the plan does not mention and fails it. This happened on PR #18 (Task 487): Step 910 added the `.gitignore` line the owner asked for, validate Step 943 failed it as an unplanned change, and execute Step 959 removed it.
- **Give validate the same input execute got.** The Manager already stores the owner's feedback and the PR comments on each execute Step's `input`. Reading those back, rather than inventing a second record, keeps one source of truth and uses the fields the context already renders. Passing them as `feedback` and `comments` (not new fields) means validate and execute describe the owner's words identically.
- **"Since the last gate."** A gate is where the owner's attention was last taken, and a passing validate is what leads to one (a merge request, or a comment round before it). Anything the owner said before that passing validate has been judged. Everything after it is current direction. This window includes the execute that answers "Request changes" or a comment round, and it carries across the fail → execute → validate loop, so a second validate round does not forget the first execute's feedback. A pass closes the window, so old direction does not leak into later reviews.
- **Why not use only the immediately preceding execute.** On a fail round that execute's input is `findings`, which holds no owner text. Validate would lose the direction in exactly the sequence PR #18 shows (Steps 910 → 943 → 959).
- **Only `feedback` and `comments`.** Findings are validate's own earlier output and are not the owner's direction. `merge_error`, `guidance` and `qa` are about other things and execute handles them.
- **The rule, as stated in the prompt.**
  1. The owner's `feedback` and `comments` are part of the spec, together with the plan.
  2. A change the owner asked for that is outside the plan is correct. Validate checks that it was made, that it does what the owner said, that it has a test where the repo expects one, and that the design section records it. It never reports it as unplanned or unrelated.
  3. If the change is missing or is not recorded in the design section, that is a finding, because the request was not met.
  4. Where the owner's direction conflicts with the plan, the owner wins and the `summary` says so in a sentence ("The plan said X; the owner asked for Y, and the PR does Y"). The summary is what the Manager puts in the PR note, so the owner sees it at the gate.
  5. A finding must never ask execute to remove, revert or weaken something the owner asked for. If validate thinks the request itself is wrong, it says so in the summary and still passes.
- **Where the rule lives.** Policy for judgement is a prompt matter, so the rule is in `validate.md`. The Manager has no way to tell semantically whether a finding contradicts the owner. The second protection is in `execute.md`: execute keeps owner-requested changes even if a finding says otherwise, and says why in its summary. Together they block the PR #18 outcome from both ends. No change to `ValidateOutcome` (verdict and findings stay). The conflict note travels in `summary`, which `request_merge` already puts in the PR note.
- **Verification case.** Development architecture §8 and platform architecture §16 say the verification set grows from the owner's corrections at a gate. The eval runner and fixture format are a later roadmap Task (`docs/roadmap/knowledge-evals-ratchet-learnings.md`, Lane A), so this Task does not build a runner. It writes one case in the shape that brief describes (a directory beside the app, naming what it covers, its input, its expected checks, and its origin), in `apps/development/evals/validate-owner-direction/case.yaml`:
  - `covers`: the validate Step.
  - `origin`: PR #18, Task 487, Steps 910, 943 and 959.
  - `sequence`: the plan section (without the `.gitignore` line); the owner's comment asking for the `.gitignore` line; the execute outcome that added it; the diff summary.
  - `expect`: validate's input contains the comment; the prompt states the rules above; a verdict that lists the `.gitignore` line as unplanned is wrong (`forbidden_findings: [".gitignore"]`, `verdict: pass`).
  The test in step 6 checks the deterministic part (the case is well-formed, and replaying its sequence through the Manager gives validate that input). The model-graded part (validate's verdict on that input) is for the runner when it exists; the case already holds the expected verdict. The case is described as such in its `notes` field, so the later runner Task can adopt it without rewrite. The design section is amended at that point if the format changes.
- **Out of scope.** No new `StepInput` fields, no change to how comments are ingested (Task 2), no change to validation rounds or retry limits, no runner.

### As built

Built as planned. `owner_direction` in `tasks.py` returns a `StepInput` with the feedback and de-duplicated comments of execute Steps after the latest passing validate; `task_step_done` passes it to validate. `validate.md` and `execute.md` carry the rule. The case is `apps/development/evals/validate-owner-direction/case.yaml`, loaded by `tests/test_validate_owner_direction_case.py` (uses `pyyaml`, already a platform dependency). The four Manager tests are in `test_mgr_tasks.py`; `test_context.py` checks the prompt phrases (`revert` stands for the "never undo" rule).


## Task 4: Inbox cards show the Project the note relates to

### Plan

1. In `platform/core/client/schemas.py`, add `project_title: str | None` to `NoteOut`.
2. In `platform/core/client/queries.py`, add `note_out(db, row) -> NoteOut`. It validates the row and fills `project_title` from the Note's Project. Use it in `notes()` (resolving titles with one query for all Projects the Notes name, not one per Note) and in `core/client/app.py` at `get_note` and `raise_note`, the other places that build `NoteOut`.
3. Regenerate the UI's API types (`npm run gen-api` in `platform/ui`) so `src/api.ts` carries `project_title`.
4. In `platform/ui/src/pages/Inbox.tsx`, render the title in the card's `.s` line, after the app tag, as a second tag-style chip. Render nothing when `project_title` is null. Add a small style in `styles.css` only if the existing `.tag` look does not distinguish it enough (e.g. a `.proj` modifier with an ellipsis for long titles).
5. Tests:
   - API (`platform/tests/client/test_api.py`): an owner Note raised about a Project (`project_id` in the body) lists with `project_title` equal to that Project's title. A Note raised by a Manager for a Task shows the Task's Project title. A new-Project note and a plain Core Note have `project_title` null. `GET /api/notes/{id}` returns the same.
   - UI (`platform/ui/src/pages/Inbox.test.tsx`, new, vitest + testing library as used by `RaiseNote.test.tsx`): render `Inbox` with Notes with and without `project_title`. The card shows the title when set and nothing extra when null.
6. Run `platform/check`.

### Design

- **How Notes link to Projects.** `NoteRow` has `project_id` (set by Managers when raising for a Project), `task_id` and `target_project_id` (set on owner Notes raised about a Project). Notes carry no Project name. The UI could look one up in `/api/projects`, but Inbox does not load that list, and it only lists some Projects.
- **Resolution order.** `project_id`, else `target_project_id`, else the Project of `task_id`'s Task, else none. Notes raised by a Manager for a Task may lack `project_id`, so the Task fallback keeps the card accurate. Both Project ids and the Task fallback are read from State, the same place `queries.py` already reads.
- **Server-side, not client-side join.** Putting `project_title` on `NoteOut` leaves the UI as a pure render, uses one request, and keeps the join where the data is. Existing ids stay unchanged. The field is derived at read time rather than stored on `NoteRow`, so no migration or fact change is needed, and a later rename of a Project (Task 6) shows up in the Inbox with no extra work.
- **Name = Project `title`.** `ProjectRow` has `title`, not `name`; the UI calls it the Project's title elsewhere, so the card uses that.
- **Unknown Project.** If the id has no row (should not happen), `project_title` is null and nothing shows.
- **Out of scope.** The Note detail pane (`NoteDetail`) is unchanged, and so is linking the chip to the Project page. Both are easy follow-ups.

### As built

As planned, except that the helper is `note_outs(db, rows)` (with `note_out` for a single Note) and it uses two queries for the Task fallback and the titles. `get_note`, `raise_note`, `answer_note` and the Task detail's Notes also use it. The chip is a `.tag.proj` with an ellipsis. Tests: `test_notes_carry_their_project_title` and `Inbox.test.tsx`.


## Task 5: Back, forward and history buttons for moving between pages

### Plan

1. Add `platform/ui/src/lib/route.ts`: move `parseRoute` and the `Route` type out of `App.tsx` so modules and tests can import them.
2. Add `platform/ui/src/lib/history.ts`, a pure module with no DOM access:
   - `type Nav = { entries: string[]; index: number }` (entries are location hashes, e.g. `#/tasks/12`).
   - `visit(nav, hash)`: if `hash` equals `entries[index]`, return `nav` unchanged. Otherwise drop the entries after `index`, append `hash` and move to it. The list is capped at 50 entries, dropping the oldest.
   - `jump(nav, i)`: move `index` to `i`, clamped to the list.
   - `canBack(nav)`, `canForward(nav)`, and `recent(nav, n)`, which returns the entries newest-first with their index, for the history list.
   - `label(hash)`, giving a page name such as "Inbox", "Projects", "Task 12", "Project 3", "Note 7", using `parseRoute`.
   - `load()` and `save()`, which read and write `Nav` as JSON in `sessionStorage`, tolerating missing or corrupt data and an unavailable `sessionStorage`.
3. Add `useNav()` in `App.tsx`, on top of the existing hash listener. It holds a `Nav` in state, seeded from `load()` and the current hash. On `hashchange` it applies `visit` (so ordinary in-app links record a new page) and saves. It returns `{ nav, back, forward, go(index) }`. Each of these applies `jump` and then calls `location.replace(entries[target])`, so the in-app stack moves and the browser's own history is neither used nor grown. The resulting `hashchange` finds the hash equal to the current entry, and `visit` does nothing.
4. Add `platform/ui/src/components/HistoryNav.tsx`, rendered at the top of the rail under the logo. These are controls inside the app's own UI:
   - `‹` Back and `›` Forward buttons, with `title` and `aria-label`, `disabled` at the ends of history.
   - A `▾` History button opening a popover with the most recent 10 pages (newest first) and the current page marked. Clicking an entry calls `go`. The button is disabled when there is one entry or none. The popover closes on selection, on Escape, and on an outside click.
   - Props are `nav`, `onBack`, `onForward` and `onGo`, so it renders statically.
5. Keyboard: `Alt+←` and `Alt+→` call back and forward, registered in `useNav` and ignored while focus is in an input, textarea or select.
6. Styles in `styles.css`: a `.hnav` row using the existing `.ri` button look, a `.hmenu` popover, and `button:disabled` dimmed with `cursor: default`.
7. Tests (vitest, as in `Inbox.test.tsx` and `RaiseNote.test.tsx`; there is no DOM environment, so behaviour is tested on the pure module and with `renderToStaticMarkup`):
   - `history.test.ts`:
     - A first visit gives one entry, with back and forward both disabled.
     - Visiting A, B, C gives `canBack` true and `canForward` false.
     - `jump` back to B enables both.
     - `jump` to A disables back and leaves forward enabled.
     - Visiting a new page from B drops C.
     - Revisiting the current hash adds nothing.
     - A jump followed by `visit` of the same hash is a no-op.
     - The 50-entry cap holds.
     - `recent` is newest-first and capped.
     - `label` covers each page and id.
     - `load` returns a fresh `Nav` on corrupt JSON.
   - `HistoryNav.test.tsx`:
     - At the start, Back and Forward both render `disabled`.
     - In the middle, both are enabled.
     - At the end, Forward is disabled and Back enabled.
     - A one-entry history disables the History button.
     - The open menu lists labels newest-first and marks the current one.
   - `route.test.ts`: unknown pages go to inbox, and ids parse.
8. Run `platform/check` (it includes `npm run check`: type-check, vitest, build).

### Design

- **Buttons live in the single-page app.** The owner wants controls inside the app, not the browser's own back and forward. So the app owns the navigation stack and the buttons act on it. The browser buttons are not part of the feature. Back, forward and history selection use `location.replace`, so they do not touch or depend on the browser's history. If the owner does press the browser's buttons, the hash changes and is recorded as an ordinary new visit. Nothing breaks, but those buttons are unsupported.
- **Build on the hash routing.** The UI routes with `location.hash` and a `hashchange` listener, with no router library. Adding one would be heavy and would change every link. Keeping the hash means existing links and reloads keep working, and the stack is a record of what the hash has shown.
- **No direction inference.** Because the buttons set the index themselves before changing the hash, `hashchange` only ever means "a new page was opened" or "the hash matches where we already are". This keeps `visit` simple and removes the ambiguity of guessing back from forward when a page appears twice.
- **Persist in `sessionStorage`.** A reload (including the PWA refreshing on a Core deploy) keeps the list, and a new tab starts empty. Nothing is sent to Core, since this is view state and not a Fact or State.
- **Placement.** The desktop reference prototype (`design/desktop-ui.html`) has a top bar with logo, search and avatar, and no history controls. The real UI has no top bar and puts navigation in the rail, so the controls go at the top of the rail under the logo, using the prototype's `.ri` button, colour and radius tokens. No new visual language is added. If a top bar arrives later, `HistoryNav` moves into it unchanged.
- **Granularity.** Entries are whole hashes, so `#/tasks/12` and `#/tasks` are different pages. State that isn't in the hash (an open popover, `RaiseNote`) is not recorded.
- **Out of scope.** Search, labels resolving to a Task's or Project's name (labels use the page and id, since resolving needs API data), and syncing history across devices.

### As built

Built as planned. Small additions: `fresh()` in `history.ts` makes a one-entry `Nav`; `load(hash)` also visits the current hash so a reload on a new page is recorded; `HistoryNav` takes an optional `initialOpen` prop so the open menu can be tested statically. The old `useRoute` was replaced by `useNav`, and the route is derived from the current entry. Alt+←/→ is in `useNav`. `platform/check` passes.

## Task 6: Let the owner rename a Project and edit its description

### Plan

1. **Request.** In `platform/core/work/projects/facts.py` add `ProjectReviseRequested(Request)` with `project_id`, `title`, `goal`. Export it from `core/work/__init__.py`.
2. **Handler.** In `core/work/handlers.py` add `revise_project`, registered in `core/work/register.py`. It strips both fields and rejects an empty title or goal. It rejects an unknown Project, and a Project that is not `active`. If neither value changes, it emits nothing. Otherwise it appends `ProjectRevised` with the new title and goal.
3. **Policy.** In `core/policy/scope.py` add `"ProjectReviseRequested": frozenset({"owner"})`. Managers keep revising through plan changes.
4. **Projector.** `_project_revised` already sets title and goal and touches activity. Change nothing unless a test shows a gap.
5. **Client API.** In `core/client/schemas.py` add `ProjectReviseIn` (`title`, `goal`, both optional, each defaulting to the current value). In `client/app.py` add `POST /api/projects/{id}/revise`. It mirrors `abandon_project`: 404 for an unknown Project, submit as `OWNER`, return `ProjectDetailOut`. A handler rejection returns 422 with a message. Regenerate `platform/ui/src/api.ts` with the repo's openapi generator (`client/openapi.py`), not by hand.
6. **UI.** In `platform/ui/src/pages/Projects.tsx` add an Edit button beside the title and goal for an active Project. It swaps them for a title input and a goal textarea, with Save and Cancel. Save posts to `/revise` and refreshes the Project. Errors show in the existing `.err` block. It reuses the existing `.btn` and `.prose` styles.
7. **Development app.** Check that `context.py` ("Project goal"), `manager/notes.py` and `plan_render.py` read title and goal from the Project row on each use, so no change is needed. Fix any place that caches them.
8. **Tests.**
   - `platform/tests/work/`:
     - The handler emits `ProjectRevised` for a changed title or goal.
     - It trims whitespace.
     - It rejects an empty title or goal.
     - It rejects a missing Project and a non-active Project.
     - It emits nothing when the values are unchanged.
     - The projector updates `ProjectRow` and its activity time.
   - `platform/tests/policy/`: the owner may submit it and a manager may not.
   - `platform/tests/client/`: `POST /revise` returns the new values, and `GET` shows them. It returns 404 and 422 where expected.
   - `apps/development/tests/`: after a revise, the context and plan rendering use the new title and goal.
   - `platform/ui`: a vitest test for the Project page edit flow (edit, save, new values shown, cancel restores).
9. Run `platform/check`.

### Design

- **Reuse `ProjectRevised`.** It already means "title and goal changed", and its projector is correct. The owner path only adds a new Request that produces the same Fact. Nothing downstream has to learn a new Fact. The history shows it as it does for plan changes, and the Request carries the owner as principal.
- **Full replacement, not a patch.** The Fact holds both title and goal, so the handler fills the missing one from the current row and always emits both. The API takes optional fields so the UI may send only what changed.
- **Owner only.** The task is about the owner changing things directly. Managers have the plan-change path, and policy scope enforces the split.
- **Active Projects only.** Renaming an abandoned or completed Project has no use and would blur the record, so the handler refuses it. This is easy to relax later.
- **No-op emits nothing.** A save with unchanged values stays out of the history and does not move the Project's last-activity time.
- **Development app needs no new wiring.** Development reads the Project row when it builds context and plans, so the projector update reaches it. Step 7 and its test confirm this. Plan Steps already running keep the context they were given.
- **Out of scope.** Editing the Project's `subject` (its repo), and editing Task titles. Renaming does not rename branches or design document paths, which derive from the slug fixed at creation.

### As built

Built as planned, with these details:

- The handler's rejections (empty value, unknown or non-active Project) share one error, `ProjectReviseInvalid`, which the API maps to 422. `POST /revise` checks for an unknown Project first and returns 404.
- The projector needed no change. Development needed no change: `context.py` and `notes.py` read the Project row on each use, and a test confirms it. There is no `plan_render.py` dependency on title or goal.
- UI: the Edit button is labelled "Edit title and goal". The UI has no DOM test library, so the vitest tests cover the pure `revisionOf` helper (sends only changed fields; posts nothing when unchanged) and the server-rendered `ProjectEditForm`, not a click-through.

## Task 7: Inbox: don't let a newly raised note replace the one being read

### Plan

1. In `platform/ui/src/pages/Inbox.tsx`, change `selected` to `notes.find((n) => n.id === id)`. At bare `#/inbox` nothing is selected, so the detail pane shows the existing "Select a Note" prompt.
2. Check whether `App.tsx` or anything else relies on the auto-selection (for example the open-count badge, or links to `#/inbox`). Adjust only if one does.
3. Tests in `platform/ui/src/pages/Inbox.test.tsx`, using `renderToStaticMarkup` like the existing tests:
   - Bare inbox with notes `[1]` shows the prompt and no `NoteDetail` (no "Approve" or note body). Re-rendering with `[2, 1]` still shows the prompt. This covers the bug: a newer note arriving via polling cannot put a different note, or its action buttons, in the pane.
   - With `id={1}`, rendering `[1]` and then `[2, 1]` shows note 1 both times, and note 2's detail is not shown.
   - The cards remain linked to `#/inbox/<id>`, which is the only way to select a note.
4. Run `platform/check` (it includes the UI tests).

### Design

- **Chosen: no auto-select.** The bug is that the pane showed a derived value, `needsYou[0]`, that polling can change under the reader. Of the two options in the task, removing the derivation is simpler than pinning. Pinning would need an effect that rewrites the URL on first render, and a replacing navigation to avoid a stray history entry. That would interact with the back/forward history from Task 5: it would either add an extra entry or hide the bare-inbox one. Without auto-select, a selection exists only when the URL holds an id, so the URL is the single source of truth. Back, forward and reload behave predictably, and a polled update can never change what is shown.
- **Safety property.** An action button such as "Approve & merge" is only ever rendered for the note whose id is in the URL, which the owner chose by clicking a card.
- **Cost.** The owner makes one extra click to open the newest note. That is acceptable against merging the wrong PR.
- **Unchanged.** Grouping and ordering of cards, the empty-state text, and the case of an id in the URL that matches no note (the prompt shows, as today).
- **Testing limit.** The UI has no DOM test library, so polling is simulated by rendering `Inbox` twice with a different `notes` prop. Because the component holds no selection state, this is a faithful check.

### As built

Built as planned. `App.tsx` did not rely on the auto-selection, so it is unchanged. The tests distinguish the detail pane by note body text.

## Task 8: Put the PR number in PR-ready note titles and the approve button

### Plan

1. In `apps/development/development/manager/notes.py`, replace the constant `APPROVE_MERGE` with a function `approve_merge(pr_number: int) -> NoteResponse`. It returns `NoteResponse(id="approve", label=f"Approve & merge PR #{pr_number}")`.
2. In `pr_note`, set the title to `f"PR #{request.pr_number} ready: {task.title}"` and use `approve_merge(request.pr_number)` in `responses`. Nothing else changes: the id stays `approve`, and Provenance keeps its `pr` entry.
3. Update the tests that assert the old strings:
   - `apps/development/tests/manager/test_mgr_notes.py`: the title and the label. Fixture `pr_number=2` gives `PR #2 ready: B` and `Approve & merge PR #2`.
   - `apps/development/tests/manager/test_mgr_tasks.py`: lines ~136, 139 and 205. Use `f"PR #{t.pr_number} ready: One"` and the matching label.
   - `platform/tests/e2e/test_project_flow.py` and `test_paths.py`: `title_contains="PR ready: Task one"` and the like. The number is not known up front, so match on the new tail, `ready: Task one`. If a number is available at that point, use it.
4. Run `rg "PR ready|Approve & merge"` to catch stragglers. `design/desktop-ui.html` is a static mockup and is left alone.
5. Run `platform/check`.

### Design

- **A per-note response, not a constant.** The label depends on the PR, so `APPROVE_MERGE` becomes a builder. The response `id` stays `approve`, so the Manager's response handling, the e2e `respond(..., "approve")` calls and the UI are unaffected. The number is carried only in the label.
- **Title wording.** `PR #<n> ready: <task title>` puts the number first. Two notes then differ at the start of the card title, which is the part that stays visible when it is truncated. The same label is on the button, so the number is visible at the point of action.
- **Other Gate notes.** I checked all the builders in `notes.py`. `merge_platform_pr` has no note of its own. A platform-touching PR is held at that Gate but still raises `pr_note`, which gets the treatment automatically. Its body already says "held at `merge_platform_pr`". The other notes (plan, steer, failure, empty plan, restart, info) carry no PR number. `github_failure_note` takes only a Task and Step id, and the PR number would need an extra lookup. The goal is only to disambiguate the notes where the owner takes action, so these are left unchanged. The Failure title for closing a PR (`Closing PR #n failed` in `manager/github.py`) already has the number.
- **Not changed.** `request.pr_number` is already an int on `PrMergeRequested`, so there is no None handling. Provenance keeps `pr` for traceability even though it now repeats the number.
- **Testing.** The unit tests assert exact title and label. The e2e tests use a looser substring on the Task title, because they find the note by content rather than by number.

### As built

Built as planned. `approve_merge(pr_number)` replaces `APPROVE_MERGE`; the e2e tests match on `ready: Task one` etc. No other Gate note carries a PR number, so none changed.

## Task 9: Speed up the test suite: run pytest in parallel with xdist and cut real SQLite/git use

### Plan

1. **Baseline.** On `main`, record `time platform/check tests` and `uv run pytest -q --durations=40` (today: about 450 tests under `platform/tests` plus 230 under `apps/`, roughly 40s and 50s as measured separately; the owner's figure is about 78s together). Keep the numbers for the PR description. Profile one slow Development manager test (`cProfile`) to split its 0.5–0.8s between Alembic migration in `build_core`, git/fake-`gh` subprocesses, and the rest.
2. **Parallel run.** Add `pytest-xdist` to the `dev` group in the root `pyproject.toml` (the workspace's dev group; `platform/pyproject.toml` has no dev dependencies) and refresh `uv.lock` with `uv lock`. Change `check_tests` in `platform/check` to `uv run pytest -q -n auto`. Leave `migrations-check` as a separate serial command after pytest.
3. **Isolation audit.** Under `-n auto`, and with `-n 8` to force more workers than cores, check every shared resource and fix any that is shared: ports (`test_wiring.py`, `e2e/harness.py`, `client/conftest.py`: they must bind port 0 or a free port, never a fixed one), fixed paths and `/tmp` use, the DB file (every test must use a `tmp_path` DB), `FAKE_GH_ROOT`, and process-global state (`os.environ`, `sys.path`, module-level caches). Run the suite three times in parallel and once with `-p no:randomly -n 0` to confirm no order or worker dependence. `migrations-check` already uses its own `TemporaryDirectory`; the audit confirms it, and it runs after pytest finishes, so it cannot clash with workers.
4. **Cut real SQLite/Alembic work.** The `core` fixture in `platform/tests/conftest.py` goes through `build_core` → `migrate`, which runs every Alembic revision for each test. Add a session-scoped fixture (per xdist worker, in a `tmp_path_factory` directory) that migrates one template `core.db` once. Add a function-scoped autouse fixture that makes `core.wiring.migrate` copy that template to the target path when the target does not exist (and fall through to the real `migrate` otherwise, or for a different `apps_dir`). Tests that exercise migration (`test_db.py`, `test_main.py::test_migrations_check_passes`, backup/preflight/rollback tests) opt out with a marker (`@pytest.mark.real_migrations`) and keep real Alembic. Measure after this step; keep going only if the manager tests are still slow.
5. **Cut real git/gh work where cheap.** From the slowest Development manager tests (`apps/development/tests/manager/test_mgr_*.py`, `test_validate_owner_direction_case.py`, `test_github_reader.py`) look at what they spawn. Where a test needs only PR/comment state and never inspects a clone or branch, use an in-process fake of the `GitHubTool` interface (extend `tests/fakes/github_state.py`, which already holds the state model) instead of the `gh` script plus bare repos. Do not change tests that check files, branches, merges or clones. Keep real-git and real-`gh`-script coverage in `tools/test_gh_cli.py`, `e2e/` (`test_full_project`, `test_paths`), and a small number of Development integration tests, so the real path stays proven. Each replacement must keep the same assertions; if one would weaken a test, leave it.
6. **Docs.** Update the README Check section: `pytest` now runs in parallel (`-n auto`), and say how to run serially for debugging (`uv run pytest -n 0`). `AGENTS.md` needs no change.
7. **Verify and report.** Run `platform/check` in full, then `platform/check tests` three times (flake check), and once with the `ROBOT_*` Session variables exported. Record after-timings. Put before/after timings (whole suite, plus the slowest Development manager test) in the PR description.

Testing: the suite is the test. In addition, the template-DB fixture gets a small test that a copied DB is at the Alembic heads and that a test using it can write independently of another test's copy; and the `real_migrations` opt-out is checked by one test asserting `migrate` is the real function.

### Design

- **xdist, `-n auto`.** The trial in the task description passed in 17.9s with no isolation failures, so no test restructuring is needed for correctness; the audit exists to make that a verified property rather than luck. Parallel runs add a worker startup cost, which is small against the suite size. `-n auto` goes in `platform/check`, not in `addopts`, so a developer running `pytest path::test` for one test does not pay xdist's startup and gets readable output. CI uses `platform/check tests`, so it gets the speed-up too.
- **Where the dev dependency goes.** Dev dependencies live in the root workspace `pyproject.toml` `[dependency-groups] dev`, next to `pytest` and `pytest-asyncio`; that is where it is added.
- **Template DB, not an in-memory DB.** The code under test opens the DB through `make_engine(db_path)` with WAL and a busy timeout, in several threads and engines per Core. A SQLite `:memory:` database is per connection, so switching would change behaviour and could hide locking bugs. Copying a migrated file is cheap (tens of KB), keeps the real engine, pragmas and file semantics, and drops only the repeated Alembic run. Real migrations stay covered by the tests that opt out, `migrations-check`, and the e2e tests, so "keep a few real-SQLite tests" still holds in the sense that matters: the schema is built by real Alembic once per worker, and tests for migration itself run it for real.
- **Patch point.** Patching `core.wiring.migrate` in a test fixture leaves production code unchanged. If profiling shows the migration is not the dominant cost, step 4 is dropped or reduced rather than forced.
- **Fake `gh` as a Python object, not only a script.** The script exists to test the real subprocess path (`gh_cli.py`: timeouts, env, clone reuse) and stays for that. Manager tests mostly assert Core's decisions about PR state, so an in-process `GitHubTool` over the existing state model proves the same thing without spawning `git` and `python` per call. Only tests that do not touch clones/branches switch; the choice is per test and driven by `--durations`, starting with the slowest.
- **Not in scope.** No change to `core` or app production code; no change to the UI check; the timeout-based tests (`test_gh_cli.py` hangs, harness timeouts, about 1s each) are deliberate waits and are left, though they run in parallel with the rest. Task 10 (CI warning) is separate.
- **Risk.** Shared-state flakiness under parallelism is the main one; the repeat runs in step 7 and the audit in step 3 address it. The template-copy fixture is per worker, so xdist workers never share a file.

### As built

- Added `pytest-xdist` to the root `dev` group (`uv.lock` refreshed) and `platform/check tests` now runs `pytest -q -n auto`; `migrations-check` stays serial afterwards. README Check section updated (serial debugging with `-n 0`).
- Isolation audit: tests use `tmp_path` DBs and `httpx.ASGITransport` (no ports are bound), and `ROBOT_*` is stripped by an autouse fixture. Three runs (`-n auto`, `-n 8` twice, one with `ROBOT_*` exported) all passed.
- Whole suite: 85.9s serial → 18s with `-n auto`.
- Step 4 (template DB) was dropped: profiling showed Alembic takes about 30ms of a 0.5-0.7s test; the `gh` script spawning `git` and `python` per call dominated, so the real SQLite path keeps full coverage.
- Step 5 built at the owner's request (the owner asked for the fakes even after parallelism reached about 18s): `tests/fakes/memory_github.py` is an in-process `GitHubTool` with the `FakeGitHub` test API (`open_pr`, `add_comment`, `merge_on_github`, ...). The `dev` fixture uses it by default; the `real_git` marker selects the `gh` script and bare repos. `real_git` is on the tests that prepare worktrees (`test_dev_workdir.py`, two in `test_development_steps.py`) and on two manager tests (merge on GitHub; abandon closes the PR); `tools/test_gh_cli.py` and `e2e/` still use real git. `test_memory_github.py` checks the fake itself.
- Timings: whole suite 85.9s serial, 18s with `-n auto`, about 12s with the fakes. The Development manager tests, serial: 32s before, 20s after; the slowest went from 0.73s to 0.65s (a `real_git` one), and the rest are 0.4s or less.
- Why two fakes (owner question on the PR): they stand in for different things. `FakeGitHub` + the `gh` script is a fake of the `gh`/`git` programs, so it is the only way to test `GhCli` itself (subprocess, env, timeouts, clones, worktrees) and anything that needs real branches or merges; it costs a `git`/`python` spawn per call. `MemoryGitHub` fakes the `GitHubTool` interface above `GhCli`, for tests that only assert Core's decisions about PR state. Dropping the script would lose the `GhCli` coverage; dropping the memory fake would lose most of the speed-up. They share the same test-side API, so a test switches with the `real_git` marker only. The duplication is the PR/comment bookkeeping; `test_memory_github.py` pins the in-memory fake to the same behaviour.

## Task 10: Fix the Node.js 20 deprecation warning for actions/setup-python in CI

### Plan

1. **Confirm the source.** `check.yml` has no `setup-python` step, so the warning is from a nested action. Already checked: `pyrefly-org/pyrefly` (`action.yml`, at `1.5.0` and on `main`) is a composite action whose first step is `actions/setup-python@v5`. `astral-sh/setup-uv@v10.4.0` is `node24`, and the checkout, setup-node, ruff and gitleaks steps are not involved. Confirm in the log of a recent `types` job on GitHub (the annotation names the action) and record this in the PR.
2. **Change the `types` job** in `.github/workflows/check.yml`: drop the `pyrefly-org/pyrefly@1.5.0` step and add `- run: uv run pyrefly check --output-format=full-text-with-github`. The job already runs `uv sync --locked`, so the locked pyrefly and the project venv are used. Remove the comment about the version matching `uv.lock`, or reword it to say pyrefly comes from `uv.lock`.
3. **Check locally** with `platform/check types` (it runs `uv run pyrefly check`) and run the new command to see that the output format flag works with the locked version.
4. **Push and read the CI run.** Open the PR's `check` run, confirm the `types` job passes and that no run annotation mentions Node.js 20 or `actions/setup-python`. If any other action still warns, bump it in the same way. Put the run link and the result in the PR description.

No application code, test or other configuration changes. Testing is the CI run itself; the `types` job must stay green and the gate job must pass.

### Design

- **Replace, not bump.** The warning comes from a third-party composite action that pins `setup-python@v5`, and that pin is still there on its `main` branch, so no released pyrefly action version fixes it. We cannot change what the action uses internally.
- **Run pyrefly through uv.** The action only installs pyrefly with `pip` and runs `pyrefly check`. The repo already has pyrefly locked in `uv.lock`, and `platform/check types` runs it with `uv run`. Calling it directly drops the second Python install and the `pip install`, and it uses exactly the locked version, so the version cannot drift from `uv.lock`. It also drops the `version` input and the `--python-interpreter-path` argument, because `uv run` already uses the project venv.
- **Keep annotations.** `--output-format=full-text-with-github` is what the action passes, so errors still show as annotations on the PR.
- **Alternatives rejected.** Setting `FORCE_JAVASCRIPT_ACTIONS_TO_NODE24=true` would hide the warning but not change the action, and wrapping `setup-python@v6` ourselves would add a step the job does not need.
- **Risk.** A difference in behaviour between the action's `pip`-installed pyrefly and the locked one is not possible, since the action was pinned to the same version. If the flag is not accepted by the locked version, fall back to plain `platform/check types`.
