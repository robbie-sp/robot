---
name: document-standards
description: The repository's document standards, and how to apply them when writing or editing a Markdown document, docstring or code comment. Load for any .md file, docstring or comment, including AGENTS.md and READMEs.
---

The standards:

- **Few documents.** A repository's specification and architecture, where it needs them, explain what code cannot. Everything else is code with plain docstrings.
- **Altitude.** Long-lived documents are high level: concepts, architecture, how to build and check. Implementation detail lives in the code.
- **Tense.** Documents and comments describe the current state or the target state, never a change between states.
- **One home per fact**, referenced from elsewhere.
- **Brevity.** A comment or docstring says what its element is, or why it is unusual. It does not explain how the element fits the larger picture.
- **Agent files are light.** `AGENTS.md` routes to the README, which says how to build and check, and to the long-lived documents. Ways of working live in Skills.

How to apply them:

1. **Before adding a document**, `rg` its key terms to find an existing home. Extend that home where the fact fits it, rather than writing a new file; link to it from anywhere else the fact is needed.
2. **Choose the altitude** before writing.
3. **Rewrite change-language** ("now", "no longer", "was", "used to", "new") into the current state.
4. **Trim each comment and docstring** to what the element is, or why it is unusual.
5. **For `AGENTS.md` and READMEs**, route and do not explain: link to where the explanation lives.
6. **Trim as code lands.** When a change delivers what a specification, roadmap or design document describes, cut that document down to what the code cannot say, or delete it; the code is its home. Do this in the same change.
7. **Report** each finding with file and line, under the bullet it breaks.
