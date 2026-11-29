---
name: verification
description: How to prove work is done, fixed or passing, and how to run the check and other test commands without losing the result. Load before running tests or the check, and before saying that anything is done, fixed or passing.
---

Before saying work is done, fixed or passing, run the command that proves it and read its whole output and its exit code. A claim names the command and its result ("`platform/check` exits 0, 412 passed"). A review or a change description that reports a result states what was run.

**Running the check.**

1. Run `platform/check` on its own, as the only command in the call. Never pipe it (`| tail`, `| head`, `| grep`) and never chain it with `;`, `&&` or `||`, in any form. Run any other command as a separate call.
2. Run it once. Read the full output and the exit code.
3. Never rerun it because the output was unclear. If the output must be limited, redirect it in the same call (`platform/check > /tmp/check.log 2>&1`) and read the file with the read tool in a following call.

Why: a pipe truncates the pytest summary and a chain can replace the exit code, so the session cannot tell whether the check passed and reruns it. Session 947 ran the check piped to `tail`, chained to a `grep` that exited 1, lost the summary, and ran the whole check again, about 85s.

**Other test commands** follow the same rule. A narrower run (`platform/check tests`, one test file) is fine for fast feedback while working, but the final claim rests on a full `platform/check`.

**If it fails**, the claim is "fails", with the failing output. Fix the cause (see `debugging`), then run the full check again.
