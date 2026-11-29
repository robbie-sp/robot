---
name: debugging
description: How to find the cause of a failure before fixing it. Load when a test, the check, a build or the running system fails or behaves unexpectedly, before changing any code.
---

Find the cause before changing anything. For running tests and the check, see `verification`.

1. **Reproduce** the failure with a command you can run again. If it cannot be reproduced, gather evidence (logs, inputs, environment) rather than guessing.
2. **Read the whole error**: message, stack trace, line numbers, exit code. Do not skim to the last line.
3. **Find the cause**:
   - trace backward from the symptom to where the bad value or state first appears, and fix there, not where it shows;
   - compare with a working case (another input, an earlier commit, a similar code path) and list every difference;
   - where the system has several components, add evidence at each boundary (what goes in, what comes out) and run once to see which boundary is wrong.
4. **State one hypothesis** in writing: "X is the cause because Y". Change one thing to test it. If it is wrong, revert that change and form a new hypothesis from what you learned.
5. **Fix with a failing test first**: reproduce the bug as a test (`test-first`), see it fail, then make the fix and see it pass.

**After three failed fixes, stop.** Several failures in different places mean the design is wrong, not the last guess. Do not try a fourth. Under `judgement`, flag the design problem or stop, saying what you tried and what each attempt showed.
