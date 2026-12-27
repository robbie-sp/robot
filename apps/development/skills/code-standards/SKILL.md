---
name: code-standards
description: The repository's code standards and change rules, and how to apply them while writing or reviewing code. Load before writing code, before reviewing code, and again before handing work on.
---

1. **Run the tools first**: `platform/check`, as `README.md` describes, run as `verification` says. Fix what it reports before reading further. Whatever a tool can enforce, the tool enforces; the rest of this list covers what tools cannot.
2. **Tests specify behaviour.** Write the failing test before the code, run it and see it fail for the expected reason (`test-first` has the cycle). It tests what the code does, not how. A test that pins old behaviour changes with the behaviour. For each changed behaviour, find the test that specifies it.

Then read the diff once per pass, each looking for that one thing. Report each finding under its pass, with file and line. When reviewing, use the same passes on the reviewed diff (`giving-review` has the procedure).

3. **Plain and readable.** A clever construction only where nothing simpler will do, with a line saying why.
4. **Single responsibility, at every level.** Components, modules, classes and functions each do one thing. For each new function or module, say in one sentence what it does; an "and" means it is two things.
5. **Fail loudly, where it goes wrong.** Outside input is validated where it enters, and trusted after. No look-before-you-leap checks scattered through the code, and no fallbacks or defaults for missing or malformed input. List every place outside input enters the change (arguments, files, network, environment, model output). Search the diff for `try`/`except`, `getattr` with a default, `.get(` with a default, `or <value>` and `if x is None` guards, and justify or remove each.
6. **One name per concept.** Each concept has one name and one meaning everywhere: code, tests, documents, interface. A repository's specification, where it has one, is the source of its names. For each new name, `rg` the specification and the code for it and for its synonyms. If an existing name is wrong, rename every use; a rename is never avoided because of how far it reaches.
7. **Absent only where it can be.** An optional value is used only where something can genuinely be absent, not as a placeholder, a default or a signal. For each optional value, name who can legitimately leave it absent. If nobody can, it is required.
8. **Findings outside the Step's scope** are flags: follow the `judgement` Skill.

**Changes.** A change is delivered as one pull request per Task. Its description is visual first (before-and-after screenshots for a UI change), then a short summary of what changed and why, a link to the Task page, and the checks run; it states any departures from the Task design under a "Departures from the design" heading, with the reason, and stays current as the change evolves. Every review comment and failing check on it is either addressed or answered with a reason.
## As a lens

This Skill is also the **quality and slop lens** of a review (`giving-review`). Items 3 to 7 above are the standard; this is what else to read a diff for, and it is a deep-review lens: a light review records what it happens to see as deferred rather than as a finding.

### What to look for

1. **A duplicated helper.** For each function the diff adds, `rg` its distinctive terms and its shape elsewhere in the repository; a second near-copy of an existing helper is a candidate, and across Tasks of one Project it is the commonest one.
2. **Defensive bloat.** A check for a state the caller cannot produce, a `try`/`except` around code that cannot raise, a validation repeated after the boundary that already did it.
3. **Speculative generality.** A parameter, hook, option or layer with one caller and no second use named in the design.
4. **Leftovers.** Dead code, an unused import a linter misses because something re-exports it, a `TODO` with no owner, a scratch file, a renamed concept still spelled the old way somewhere. For anything the diff renames, replaces or supersedes, search for remaining references; none outside the diff means the old code is dead. A back-compat shim that is still called is not dead; say it was checked.
5. **A hallucinated API.** A call, keyword or attribute the library does not have, or that it has under another name: read the installed source or its documentation, never memory.
6. **A narrating comment.** A comment that restates the line below it, or explains what the code already says; `document-standards` holds the rule.
7. **A long function or a long parameter list** that does more than one thing, where splitting it by responsibility is plainly better.
8. **An unjustified suppression.** A specific `# noqa: CODE`, `# pyrefly: ignore` or `cast` that the Task does not justify. ruff already reports the blanket forms (PGH003, PGH004) and unused suppressions (RUF100).

Seeded, distilled, from [Fowler's code smells](https://refactoring.guru/refactoring/smells) and from the five categories of inefficiency measured in generated Python ([Abbassi et al.](https://arxiv.org/abs/2503.06327)): redundancy, needless work, poor idiom, weak structure, and error handling that hides.

### Known pitfalls

- **A special case added in front of a table lookup.** When a change adds a shape or branch ahead of a table lookup (a new branch in `_contract`), delete the table entries it makes unreachable in the same change. Spot a new `if` before `TABLE[key]` whose keys the table still holds. Origin: Project Spike Step and Skill, review.
- **A component factory called in a render body.** A function that returns a component (`block("p")`, `link(repository)`) makes a new component type on every call, so React remounts the subtree each render. Spot a factory call inside a component function or a `components` map built there; build it once at module level or memoise it. Origin: Project Markdown rendering, review.
- **A helper copied into a lib module.** Before adding a small helper, search `lib/` for one that does the same job (`rg` the function name and its body). Spot a private function in a diff whose name an existing module exports (`textOf`). Origin: Project Markdown rendering, review.

One line per entry: the pattern, how to spot it in a diff, and its origin (the Task or the owner correction it came from). An entry that holds for one repository only names that repository. The Project review proposes entries as recommendations, and a Task adds them; where a tool could catch the pattern it proposes a check rule instead.

### Do not report

- Anything you cannot show from the code in front of you, and anything you would have to hedge.
- Another lens's concern: intent, correctness, tests, security, architecture, documents.
- Style, formatting, naming form, import order and typing: ruff with every rule and pyrefly already report them.
- Taste. A shape you would have written differently, where the one written is plain and does one thing, is not a candidate.
- A duplication the Task's accepted design chose on purpose and states.
