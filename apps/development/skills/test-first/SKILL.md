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
## As a lens

This Skill is also the **tests lens** of a review (`giving-review`). The cycle above is what to write; this is what to read a diff for. Each candidate names the file, the line and the lines that show it.

### What to look for

1. **A changed behaviour no test specifies.** For each behaviour the diff adds or changes, find the test that would fail without it. None is a candidate.
2. **An assertion on implementation rather than behaviour.** A test that pins a private call, a call order, an internal structure or a log line breaks on every refactor and proves nothing.
3. **A test weakened to pass.** Compare each changed test with its old form: an assertion dropped or loosened (`assertTrue` over an equality, a subset over the whole value, a bare `is not None`), a case deleted, a value widened to whatever the code returns.
4. **A test skipped, marked expected-to-fail or deleted** in the same change as the code it covered, with no reason in the pull request's "Departures from the design".
5. **A mock of something that does not exist**, or of the thing under test. `rg` each patched name: a patch target the code never calls passes whatever the code does.
6. **A test that cannot fail.** No assertion, an assertion inside a branch nothing reaches, or a tautology.
7. **Surviving mutants** (deep review only). Read `platform/check deep`'s mutation output: a surviving mutant in changed code names a behaviour no test pins.

Seeded from the [test-smells catalogue](https://testsmells.org), taking only the smells a reviewer can see in a diff.

### Known pitfalls

None recorded. One line per entry: the pattern, how to spot it in a diff, and its origin (the Task or the owner correction it came from). An entry that holds for one repository only names that repository. The Project review proposes entries; where a tool could catch the pattern it proposes a check rule instead.

### Do not report

- Anything you cannot show from the diff, and anything you would have to hedge.
- Another lens's concern: intent, correctness, security, architecture, quality, documents.
- Test style, naming and layout, which the linter and this repository's own conventions cover.
- A missing test for behaviour the change does not touch.
- Coverage as a number. A line executed is not a behaviour specified.
