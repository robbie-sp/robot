---
name: document-standards
description: The repository's document standards, and how to apply them when writing or editing a Markdown document, docstring or code comment. Load for any .md file, docstring or comment, including AGENTS.md and READMEs.
---

The standards:

- **Few documents.** A repository's specification and architecture, where it needs them, explain what code cannot. Everything else is code with plain docstrings.
- **Altitude.** Long-lived documents are high level: concepts, architecture, how to build and check. Implementation detail lives in the code.
- **Tense.** Documents and comments describe the current state or the target state, never a change between states.
- **One home per fact**, referenced from elsewhere. A document that needs a term's meaning links to the context's glossary and does not define it again.
- **Brevity.** A comment or docstring says what its element is, or why it is unusual. It does not explain how the element fits the larger picture.
- **No coupling to churn.** A Skill or document does not name lower-level detail that changes often (another document's headings, section lists, locations); it points to the home and says to read it.
- **Agent files are light.** `AGENTS.md` routes to the README, which says how to build and check, and to the long-lived documents. Ways of working live in Skills.

How to apply them:

1. **Before adding a document**, `rg` its key terms to find an existing home. Extend that home where the fact fits it, rather than writing a new file; link to it from anywhere else the fact is needed.
2. **Choose the altitude** before writing.
3. **Rewrite change-language** ("now", "no longer", "was", "used to", "new") into the current state.
4. **Trim each comment and docstring** to what the element is, or why it is unusual.
5. **Remove agent-shaped prose.** Cut staged openers, fake contrasts ("not X but Y" where nobody said X), objections nobody raised, lists forced to three items, inflated words ("crucial", "robust", "seamless", "leverage", "comprehensive") and decorative bold: bold on a phrase inside a sentence for emphasis. Bold is for a run-in label a reader scans for, or a term at its definition. Lead each section with its conclusion. Never change a fact, code span, path or number while shortening.
6. **For `AGENTS.md` and READMEs**, route and do not explain: link to where the explanation lives.
7. **Trim as code lands.** When a change delivers what a specification, roadmap or design document describes, cut that document down to what the code cannot say, or delete it; the code is its home. Do this in the same change.
8. **Report** each finding with file and line, under the bullet it breaks.
## Glossaries

A context's glossary fixes its terms in one short file. Each entry follows these rules:

1. A glossary belongs to one context and holds that context's terms only; a term from another context is linked, not redefined.
2. One entry per term, never repeated in the same glossary.
3. An entry is the term in bold, then one or two sentences saying what it is.
4. Another glossary term used in a definition is in bold, so the reader sees which terms to look up.
5. An `_Avoid_` line lists the synonyms not to use, where there are any.
6. No implementation detail: no file, table, class or library names. How it is built belongs to the architecture or the code.

Entries are in alphabetical order, with no section headings. An entry looks like this:

```markdown
**Task**: The single unit of work. It completes and produces a **Deliverable**.
_Avoid_: ticket, job
```

## As a lens

This Skill is also the **documents lens** of a review (`giving-review`). The standards above are what to write; this is what to read a diff for. In a light review the intent lens covers documents; this lens runs in a deep review.

### What to look for

1. **A document the change contradicts.** For each behaviour the diff changes, `rg` the README, the architecture documents and the docstrings for what they say about it; a document left describing the old behaviour is a candidate.
2. **A fact in two places.** For each fact the diff adds to a document, `rg` its key terms for an existing home; the second copy is the candidate, and the fix is a reference.
3. **Wrong altitude.** Implementation detail in a long-lived document, or a concept the code cannot say left only in a comment.
4. **Change-language.** "now", "no longer", "was", "used to", "new": a document describes the current state, not the move to it.
5. **A new document that did not need to exist**, where an existing home would have taken the fact.
6. **A document the change delivers and does not trim.** Where the code now carries what a specification, roadmap or design document described, that document is cut down or deleted in the same change (step 7 above).
7. **A comment or docstring that says more than what its element is, or why it is unusual.**
8. **Coupling to churn.** Detail that changes often (a document's headings, a list of sections, file or line locations) where a pointer to its home would do; it goes stale, so the fix is to point and not repeat.

### Known pitfalls

- **Facts only in a working document.** A Task's plan or a pull request's "Departures from the design" can hold facts nothing else records (tool behaviours, open flags). Before the Project review closes the Project, check each such fact against a lasting home. Origin: the Standards and Skills foundation Project.
- **Stale Task numbers after work moves between briefs.** A brief that marks Tasks moved or not built leaves other documents citing the old numbers. Search the repository for the old references (for example `rg 'Core completion Task'`) in the same change. Origin: the Core completion Project.

One line per entry: the pattern, how to spot it in a diff, and its origin (the Task or the owner correction it came from). An entry that holds for one repository only names that repository. The Project review proposes entries; where a tool could catch the pattern it proposes a check rule instead.

### Do not report

- Anything you cannot show from the diff or from the document, and anything you would have to hedge.
- Another lens's concern: intent, correctness, tests, security, architecture, quality.
- Prose style, wording and tone, where the fact is right and in one place.
- A document the owner wrote or asked for in these words.
