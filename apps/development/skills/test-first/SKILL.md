---
name: test-first
description: The test-first cycle for new behaviour and bug fixes - failing test, least code, tidy. Load before writing or changing code that has behaviour.
---

The standard is `code-standards` item 2; this is how to do it. For running tests, see `verification`.

One cycle, in order:

1. **Write one failing test** for one behaviour. Name it for the behaviour. Test what the code does, not how it does it.
2. **Run it and see it fail** for the expected reason: the behaviour is missing, not an error, typo or import failure in the test. If it fails for another reason, fix the test first. If it passes, it tests nothing new; rethink it.
3. **Write the least code** that makes it pass.
4. **Run it and see it pass**, with the other tests still green.
5. **Tidy** with the tests green, running them after each change. Then start the next cycle.

**The first test** is the simplest case that forces the interface to exist, then edge cases and errors one by one.

**A bug** starts with a test that reproduces it and fails for the reported reason. The fix makes it pass, and the test stays.

**Do not**:
- write code before its test. If you did, delete it and start from the test; do not keep it as a reference.
- pin implementation detail (private calls, call order, internal structure) when the behaviour is what matters; such a test breaks on every refactor.
- test several behaviours in one test, or add behaviour the failing test did not ask for.
