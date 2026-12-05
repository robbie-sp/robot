# Robot small fixes

## Task 1: Fix the five failing platform/check Python tests

### Design

**Root cause.** All five failures are one cause: the pinned pi extensions (`apps/development/extensions`, holding `pi-subagents`) were never installed in the checkout, because `node_modules` is gitignored and a fresh worktree has none. Reproduced on a fresh worktree: 5 failed, 910 passed. After `npm ci --prefix apps/development/extensions` the full suite passes (915 passed) with no code change.

```
fresh worktree ── no extensions/node_modules
   ├─ test_the_pinned_extensions_are_installed   fails: "not installed: ['pi-subagents']"
   └─ validate Step profile names pi-subagents (steps.py: step_extensions)
        → Session fails to start → Step failed twice → Task blocked
        → e2e tests never see the "ready: Task one" Note:
          test_full_project, test_merge_failure_reruns_execute,
          test_pr_closed_on_github, test_platform_pr_uses_platform_gate
```

The tests are right and stay as they are: the first fails clearly and says how to fix it, and the e2e tests correctly fail when a validate Session cannot start. Skipping the first would hide exactly the state that breaks the other four. The installer (`deploy/update.sh`), README Setup and the CI tests job already install the extensions. Only `platform/check`, "the one check", does not, so it passes or fails depending on setup that was done by hand.

**Fix.** `platform/check` installs the pinned extensions before it runs the tests, as `check_ui` already runs `npm ci` for `platform/ui`. Then `platform/check` and `platform/check tests` pass from a fresh checkout. `npm ci` is deterministic from the lockfile and cheap when `node_modules` is current.

**Before and after.** Before: `platform/check` in a fresh worktree fails 5 tests. After: it installs the extensions, then passes in full.

**Out of scope.** Test changes, the installer, and CI (its separate install step stays for its cache).

### Plan

1. In `platform/check`, add `check_extensions()` running `npm ci --silent --prefix apps/development/extensions`, and call it first in `check_tests` (so `check python`, `all` and `tests` all get it; the script already cds to the repo root). Guard like `check_ui` with `[ -d apps/development/extensions ]`. Test: remove `apps/development/extensions/node_modules`, run `platform/check tests`; it installs and passes. Run it again with it present to confirm it still passes.
2. In `README.md` → Check, add that `platform/check` installs the pinned pi extensions before the tests. Keep the Setup note, which still serves running tests directly with `pytest`.
3. Run the full `platform/check` and confirm it passes in full (all Python tests, the UI check included). Do not edit any test.
