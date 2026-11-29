---
name: code-standards
description: How to follow the repository's code standards and change rules while writing or reviewing code. Load before writing code, before reviewing code, and again before handing work on.
---

Standards: [Code](../../../../context/development/specification.md#code) and [Changes](../../../../context/development/specification.md#changes). Every point under both headings holds.

1. **Run the tools first**: `platform/check`, as `README.md` describes. Fix what it reports before reading further.
2. **Write the failing test before the code.** Run it and see it fail for the expected reason. It states the behaviour, not the implementation.
3. **Read the diff once per heading under Code**, in the order the specification lists them, each pass looking for that one thing. Report each finding under its heading, with file and line. When reviewing, use the same passes on the reviewed diff.
4. **Plain and single responsibility:** for each new function or module, say in one sentence what it does. An "and" means it is two things.
5. **Fail loudly:** list every place outside input enters the change (arguments, files, network, environment, model output). Each is validated there and trusted afterwards. Search the diff for `try`/`except`, `getattr` with a default, `.get(` with a default, `or <value>` and `if x is None` guards, and justify or remove each.
6. **One name per concept:** for each new name, `rg` the specification and the code for it and for its synonyms. Use the specification's name. If an existing name is wrong, rename every use.
7. **Absent only where it can be:** for each optional value in the diff, name who can legitimately leave it absent. If nobody can, it is required.
8. **Tests:** for each changed behaviour, find the test that specifies it. A test that pins old behaviour changes with the behaviour.
9. **Findings outside the Step's scope** are flags: follow the `judgement` Skill.
10. **Changes:** the pull request description follows the Changes section.
