---
name: test-first
description: The test-first cycle for new behaviour and bug fixes - failing test, least code, tidy. Load before writing or changing code that has behaviour.
---

The standard is `code-standards` item 2; this is how to do it. For running tests, see `verification`.

One cycle, in order:

1. **Name the break** before the test body: the production change that would make the test fail. If none comes to mind, or the only one is a deliberate decision (a constant, a message), test the behaviour that depends on it instead.
2. **Write one failing test** for one behaviour. Name it for the behaviour. Test what the code does, not how it does it.
3. **Run it and see it fail** for the expected reason: the behaviour is missing, not an error, typo or import failure in the test. If it fails for another reason, fix the test first. If it passes, it tests nothing new; rethink it.
4. **Write the least code** that makes it pass.
5. **Run it and see it pass**, with the other tests still green.
6. **Tidy** with the tests green, running them after each change.
7. **Mutate in your head** before finishing: change a constant, a branch, a return value and a check in the code you wrote. A test must fail for each realistic change; add the missing test, or remove the one that cannot fail. Then start the next cycle.

**The first test** is the simplest case that forces the interface to exist, then edge cases and errors one by one.

**A bug** starts with a test that reproduces it and fails for the reported reason. The fix makes it pass, and the test stays.

**Do not**:
- write code before its test. If you did, delete it and start from the test; do not keep it as a reference.
- pin implementation detail (private calls, call order, internal structure) when the behaviour is what matters; such a test breaks on every refactor.
- test several behaviours in one test, or add behaviour the failing test did not ask for.
- compute an expected value with the code under test or its helpers; use literals worked out by hand.
- assert on a mock; assert on the component's result or effect.
- mock what the test could run for real, even when asked to for speed: a pure helper, a temp file, a local database or a subprocess on controlled input run in milliseconds, so use `tmp_path` and the real helper. Mock only at the slow or external level (network, clock, payment, email), after you have learned what the real call does; the double takes the arguments and returns the shapes the real one does, and covers its branches. If the setup outgrows the test, use the real component.
- test text. A test of a script runs it on controlled input. Do not grep a script, Skill or config for a line: it proves only that the source is the source. Prose for humans earns no test; a structure check (a file, a name, a heading, a link) is not text.
- add a method to a production class that only tests call; put it in test utilities.
- test the framework, or a trivial constructor, getter or constant, unless it validates, derives or causes an effect.
- write all the tests before any code; write one test, then its code.

## As a lens

This Skill is also the **tests lens** of a review (`giving-review`). The cycle above is what to write; this is what to read a diff for. Each candidate names the file, the line and the lines that show it.

### What to look for

1. **A changed behaviour no test specifies.** For each behaviour the diff adds or changes, find the test that would fail without it. None is a candidate.
2. **An assertion on implementation rather than behaviour.** A test that pins a private call, a call order, an internal structure or a log line breaks on every refactor and proves nothing.
3. **A test weakened to pass.** Compare each changed test with its old form: an assertion dropped or loosened (`assertTrue` over an equality, a subset over the whole value, a bare `is not None`), a case deleted, a value widened to whatever the code returns. Method: in the diff, look for removed `assert` lines in test functions with no replacement among the lines added nearby.
4. **A test skipped, marked expected-to-fail or deleted** in the same change as the code it covered, with no reason in the pull request's "Departures from the design".
5. **A mock of something that does not exist**, of the thing under test, or where the real component could run. `rg` each patched name: a patch target the code never calls passes whatever the code does.
6. **A test that cannot fail.** No assertion, an assertion inside a branch nothing reaches, or a tautology.
7. **A mirror assertion.** The expected value comes from the code under test or its helper. Name the assertion line and the call that produces both sides.
8. **A change detector.** A test only a deliberate decision can fail: a constant's value, a message's exact wording. Name the test and the constant or string it repeats. Not a candidate: a check of structure (a file, a name, a heading, a link).
9. **An assertion on a mock** rather than on the component, or a double with fewer arguments, branches or fields than the real call. Name the assertion and the mock, and what the real call takes or returns that the double does not.
10. **A test of text.** An assertion that a script, Skill or config contains a string. Name the file read and the string. Not a candidate: a check of structure.
11. **A production method only tests call.** `rg` its name: every caller is under the tests. Name the method and the callers.
12. **A test of the framework or of a trivial member.** The only thing it can fail on is the library or an assignment. Name the test and what it repeats. Not a candidate: a constructor that validates, a getter that derives.

Seeded from the [test-smells catalogue](https://testsmells.org), taking only the smells a reviewer can see in a diff.

### Known pitfalls

- **A self-proving test.** A test that compares a function's result with the expression it is built from, or that only shows the standard library raises, proves nothing. Spot it where the assertion's expected side repeats the code's own expression, or the only failure is a stdlib exception. Make the rule a function that returns problems and test it on a bad and a good input. Origin: Restore Skill testing, `test_lens_eval_cases.py`.
- **A test that waits on a child process by fixed time.** It fails on a loaded machine. Poll for the child's own signal (a pid file with content) under a bound, and give the process under test a timeout several times the slowest start-up. Spot a short fixed timeout or sleep before reading a child's state. Origin: Project Additional fixes, Task 3.

One line per entry: the pattern, how to spot it in a diff, and its origin (the Task or the owner correction it came from). An entry that holds for one repository only names that repository. The Project review proposes entries; where a tool could catch the pattern it proposes a check rule instead.

### Do not report

- Anything you cannot show from the diff, and anything you would have to hedge.
- Another lens's concern: intent, correctness, security, architecture, quality, documents.
- Test style, naming and layout, which the linter and this repository's own conventions cover.
- A missing test for behaviour the change does not touch.
- Coverage as a number. A line executed is not a behaviour specified.
