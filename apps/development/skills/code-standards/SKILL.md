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

**Changes.** A change is delivered as one pull request per Task. Its description is visual first (before-and-after screenshots for a UI change), then a short summary of what changed and why, a link to the Task's design section, and the checks run; it states any departures from the Task design and why, and stays current as the change evolves. Every review comment and failing check on it is either addressed or answered with a reason.
