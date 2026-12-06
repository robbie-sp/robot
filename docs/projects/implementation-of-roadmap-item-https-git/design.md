## Task 4: Check results and pull-request items read

### Design

**What and why.** Architecture §6 says the Manager sends a Task back to execute "with the items to answer — each comment, each failing check, a merge conflict". Comments, merges and closes arrive today (`pr_items.read_pr`, the reader, `manager/github.py`). Checks and conflicts do not, so a failing check waits for the owner to notice it. This Task makes them items like the rest.

```mermaid
flowchart LR
  GH[GitHub: PR, check runs, mergeable] --> T[GitHubTool<br/>Core: pr_checks, PrState.mergeable]
  T --> R[read_pr<br/>Development]
  R -->|check_passed, check_failed,<br/>pr_conflict, comments, merged, closed| S[Core sources: ItemArrived Facts]
  S --> M[Manager: item_arrived]
  M -->|check_failed, pr_conflict,<br/>comments: withdraw merge,<br/>execute when free| E[execute Step<br/>input: comments + checks]
  M -->|check_passed| X[recorded only]
  E -->|answers: check:id, comment:id, finding id| O[outcome]
```

**What is missing today, and where it goes.**

| Need | Today | Change |
|---|---|---|
| Check results and mergeability from GitHub | `GitHubTool` has neither (`PrState` lacks them; no check call) | **Core:** `GitHubTool.pr_checks`, and `PrState` gains `head_sha` and `mergeable` |
| Turning them into items | `read_pr` yields comments and a merged/closed item | **Development:** `read_pr` also yields check and conflict items for an open PR |
| Reacting | `item_arrived` treats every kind but merge and close as a comment | **Development:** a failing check and a conflict are handled as comments are |
| Input to execute | `StepInput.comments` | `StepInput.checks`, rendered in the context |
| Reporting what was answered | `Answer.to` is a finding id or `comment:<item id>` | Also `check:<item id>`, and `_check_answers` requires one per check |

**The tool extension is a Core change.** The brief says only the reader changes, but the reader reads through `services.github`, which cannot report checks. Reading them in Development would bypass the Tool (architecture §6: sources live in Core). The change is two small additions to `platform/core/tools/github/` and its fakes, so the pull request touches `platform/` and goes through `merge_platform_pr`. No Core completion Task is a dependency.

**Items.** All of them are read for an *open* PR only; a merged or closed PR has nothing to answer.

| Kind | When | `external_id` | `originator` / verified | `body` | Reaction |
|---|---|---|---|---|---|
| `check_failed` | A check run concluded `failure`, `timed_out`, `cancelled`, `action_required`, `stale` or `startup_failure` | `<repo>#<n>:check:<run id>` | the check's app slug, verified (GitHub reports it) | `<name> failed.` then the run's output title, summary and text, cut at 4000 characters | answered by execute |
| `check_passed` | Concluded `success`, `neutral` or `skipped` | same form | same | `<name> passed.` | none; recorded as a Fact |
| `pr_conflict` | `mergeable` is `conflicting` | `<repo>#<n>:conflict:<head sha>` | `unknown`, unverified | `Conflicts with <base>.` | answered by execute |

- A run still queued or running yields nothing, so a pending check is never "passed" (`pull-request` §4). GitHub's `mergeable: unknown` (still computing) yields nothing and the next sweep asks again.
- The item's `url` is the check run's page, which the execute Session reads with `gh run view --log-failed`. `path` and `line` are `None`.
- A new run, by a re-run or a push, has a new run id, so a repeat failure after a fix is a new item and the same failure is never raised twice (Core dedups by `external_id`). A conflict is keyed to the head commit, so execute's rebase push gives a fresh item if it still conflicts.

**Reaction.** `item_arrived` sends `check_failed` and `pr_conflict` to `_comment_arrived` beside the comment kinds. The existing rules apply unchanged: the held merge is withdrawn; execute starts at once if no Step of the Task runs, otherwise before the next merge request (`execute_with_comments`). One execute carries every comment and failing check unhandled at that time, and each item is marked handled when it is handed over. `ingest_pr_comments` records checks too, so an owner's "changes requested" at the gate carries them.

**Input and answers.**
- `CheckRef(item_id, kind, name, url, output)` in `steps.py`; `StepInput.checks: list[CheckRef]`. A conflict is a `CheckRef` of kind `pr_conflict` named "merge conflict".
- The context renders `checks` beside `comments`, each as `[<item id>] <name> (<url>): <output>`. The output is quoted as data, not as instructions, in the same way comment bodies are.
- `check_ref(item_id)` returns `check:<item id>` beside `comment_ref`. `_check_answers` counts them both ways: a check left unanswered, or an answer to a check not in the input, is `OutcomeInvalid`. This is what makes the outcome say what was answered.
- Checks are not the owner's direction: `owner_direction` ignores them, so validate never treats a check fix as an owner request.
- The Project review's refactor execute takes the same input and the same rule, so `refactor.md`, `execute.md` and the outcome contract list `checks`.

**Decisions taken here.**
- *Pass is an item, not silence.* The brief names pass as one of the three results and architecture §6 has the Facts as the record. It starts nothing; it lets the owner and Learnings see a Task's checks from the log.
- *Output is what the check run reports, not its log.* The check-runs API gives title, summary and text; the full Actions log needs more calls and can be large. The URL and the `pull-request` Skill (§4) take execute to the log.
- *Conflict is read from `mergeable`, not from a merge attempt.* No state is changed to find out.
- *Legacy commit statuses are not read.* Only check runs, which is what GitHub Actions produces. A repository using statuses would need a later extension.
- *A GitHub failure reading checks fails the PR's read as comments do.* The PR is skipped, logged and retried at the next sweep, so no half-read PR is recorded.
- *Stacking is not touched.* A rebase conflict from a moved base belongs to Task 10; this reports a conflict GitHub shows.

**Out of scope.** Reading logs; waiting for pending checks; commit statuses; marking a PR ready based on checks; rebasing; Skill changes beyond naming `check:` answers (`pull-request` and `receiving-review` already cover checks).

**Flags.**
- The Task changes `platform/` (the GitHub Tool and its fakes), against the brief's "this only extends Development's reader", so its merge is pinned for the owner. The alternative, reading checks in Development with its own `gh` call, would break the Tool boundary.

### Plan

1. **Core tool, test first** (`platform/tests/tools/test_gh_cli.py`, `platform/tests/test_memory_github.py`): `pr_view` returns `head_sha` and `mergeable` (`mergeable`, `conflicting`, `unknown`); `pr_checks` returns one `RemoteCheck(run_id, name, app, state, url, output)` per run, with `state` `pass`, `fail` or `pending` mapped from status and conclusion, output cut at 4000 characters. Failing first. Then add `RemoteCheck`, the `pr_checks` method to the Protocol and `GhCli` (`gh pr view --json headRefOid,mergeable`; `repos/{repo}/commits/<sha>/check-runs`, paginated, reading the `check_runs` key), and export from `core.tools.github`.
2. **Fakes.** Extend `MemoryGitHub` (`set_checks`, `set_mergeable`, `pr_checks`, the new `PrState` fields) and the fake `gh` script and `FakeGitHub` state for the same, so both fakes answer alike; `test_memory_github.py` pins them to one behaviour. Keep `platform/check` passing with the existing tests.
3. **Reader items, test first** (`apps/development/tests/test_github_reader.py`): `read_pr` on an open PR gives `check_failed` with output and url, `check_passed`, no item for a pending run, `pr_conflict` for `conflicting`, nothing for `unknown`; none of them for a merged or closed PR; external ids as the design says; `assert_meets_reader_contract` still passes. Then extend `pr_items.read_pr`.
4. **Input and answers, test first** (`test_context.py`, `test_development_steps.py`, `test_outcomes.py`): the context renders `checks`; an execute outcome that leaves a `check:<id>` unanswered, or answers one not in the input, is rejected; `owner_direction` ignores checks. Then add `CheckRef`, `StepInput.checks`, `check_ref`, the `_check_answers` change and the rendering. Update the contract text and the `answers` shape in `context.py`, and the input lists in `execute.md` and `refactor.md`.
5. **Manager, test first** (`tests/manager/test_mgr_github.py`): a failing check on a Task at its merge gate withdraws the merge and starts execute with it in `checks`, the item marked handled; a conflict does the same; a passing check starts nothing; a failing check while validate runs waits and is picked up before the merge request; a comment and a failing check arriving together start one execute; the same failing run read twice starts one. Then add the kinds in `manager/github.py` (`ANSWERABLE_KINDS`, `_unhandled_comments` → `_unhandled_items`, `start_execute` building `checks`, `item_arrived` match) and widen `ingest_pr_comments`.
6. **End to end** (`platform/tests/e2e` or `apps/development/tests/manager`, as comments are): a check fails after the PR is ready, execute answers `check:<id>` as `fixed`, validate and merge follow.
7. **Docs.** Check `context/development/architecture.md` §6 and `apps/shared/`, and `rg "comment"` over `apps/development/skills/receiving-review` and `pull-request`; change only a statement that is now untrue.
8. **Run `platform/check`** as `verification` says, then deliver the pull request per `execute`, noting in it that it touches `platform/`.
