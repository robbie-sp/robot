---
name: code-standards
description: How to apply the repository's code standards and change rules while writing or reviewing code. Load before writing code, and again before handing work on.
---

Applies [Code](../../../../context/development/specification.md#code) and [Changes](../../../../context/development/specification.md#changes). Apply every point under both headings.

1. **Run the tools first**: `platform/check`, as `README.md` describes. Fix what it reports before reading further.
2. **Write the failing test before the code.**
3. **Read the diff once per heading under Code**, in the order the specification lists them. Report each finding under that heading, with file and line.
4. **One name per concept:** for each new name, `rg` the specification and the code for it and for its synonyms. Use the specification's name.
5. **Findings outside the Step's scope** are flags: follow the `judgement` Skill.
6. **Changes:** the pull request description follows the Changes section.
