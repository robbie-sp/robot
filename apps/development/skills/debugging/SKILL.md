---
name: debugging
description: How to find the cause of a failure before fixing it. Load when a test, the check, a build or the running system fails or behaves unexpectedly, before changing any code.
---

Find the cause before changing anything. For running tests and the check, see `verification`.

1. **Reproduce** the failure with a command you can run again. If it cannot be reproduced, gather evidence (logs, inputs, environment) rather than guessing; if that does not explain it, see the last paragraph.
2. **Read the whole error**: message, stack trace, line numbers, exit code. Do not skim to the last line.
3. **Find the cause**:
   - read what changed: the diff, recent commits, new dependencies, configuration, environment;
   - trace backward from the symptom to where the bad value or state first appears, and fix there, not where it shows;
   - compare with a working case (another input, an earlier commit, a similar code path) and list every difference;
   - where the system has several components, add evidence at each boundary (what goes in, what comes out) and run once to see which boundary is wrong;
   - where reading cannot trace a bad value, log the stack and context just before the operation, to stderr; remove the logging before you commit;
   - a test that passes alone and fails in the suite is polluted by another: bisect the test files (run half the files with it, then half of the failing half) until one file is found that leaves state behind.
4. **State one hypothesis** in writing: "X is the cause because Y". Change one thing to test it. If it is wrong, revert that change and form a new hypothesis from what you learned.
5. **Fix with a failing test first**: reproduce the bug as a test (`test-first`), see it fail, then make the fix and see it pass. A test waits for the condition (poll for the state, await the event), not a guessed delay. A fixed delay stays only with a comment giving its reason.

**After three failed fixes, stop.** Several failures in different places mean the design is wrong, not the last guess. Do not try a fourth. Under `judgement`, flag the design problem or stop, saying what you tried and what each attempt showed.

**If no root cause is found** (the failure is environmental, timing or external), do not guess a fix. Write down what you investigated, handle the failure (a retry, a timeout, a clear error), add logging that will show the cause next time, and report it as a flag under `judgement`.
