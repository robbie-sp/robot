---
name: architecture
description: "What to look for when reading a change against a repository's architecture documents: boundaries, dependency direction, vocabulary, single responsibility. Load before changing a component's shape, and when reviewing a change for architecture."
---

One lens: does the change fit the shape the repository's architecture documents describe. Read those documents before the diff — in this repository they are `context/specification.md`, `context/platform-architecture.md` and `context/development/architecture.md`. `code-standards` holds the standard; this is what to read a diff for. Each candidate names the file, the line, and the document sentence it departs from.

## What to look for

1. **Fit with the documents.** For each component the diff touches, find what the documents say it is and what it owns; a responsibility that lands in the wrong component, or in one the documents do not describe, is a candidate.
2. **Dependency direction.** List every import, call, event and shared type the diff adds between components, and ask which way the documents point that arrow; a governing layer depending on a domain, or a lower layer reaching back up, is a candidate.
3. **A boundary crossed where a tool cannot see it.** The contracts in `pyproject.toml` read direct imports only, so search the diff for `importlib`, `__import__`, a module, class or entry-point named in a string, a registry, plugin or settings lookup, and a path assembled at runtime, and ask which component each resolves into. This is the lens's most valuable check.
4. **The specification's vocabulary.** For each name the diff introduces, `rg` the specification for it and for its synonyms; a concept the specification already names, called something else in code, test, interface or document, is a candidate.
5. **Single responsibility, at module and component level.** Say in one sentence what each module and component the diff adds or changes does; an "and" means two, and a module that is a bag of unrelated helpers is a candidate.
6. **Consistency with existing patterns.** Find the nearest existing component doing the same kind of work and compare shape, layering and naming; a second way of doing what the repository already does, with no reason given, is a candidate.
7. **An abstraction with one use.** For each base class, protocol, generic parameter, wrapper, hook, factory and configuration option the diff adds, `rg` its uses; one caller, and no second named in the design, is a candidate.
8. **A shallow or leaky module.** For each function, class or module the diff adds, compare its signature with its body. A signature as complex as its body, a wrapper that only forwards a call, or a caller that must know an internal detail (a field order, a sentinel value, a file layout) is a candidate. Evidence: the signature and body side by side, or the caller line that depends on the internal. Check 7 is the layer with one use; this is the layer too thin to hide anything.
9. **Two modules that change together.** A rule, constant or format held in two modules, so that changing one without the other breaks behaviour, is a candidate. The fix is one owner.

Checks 8 and 9 do not apply where the architecture documents or the Task's accepted design settle the shape.

Seeded from a list of smells specific to agent-written code, distilled ([Zhu, Tsantalis and Rigby, AI-Generated Smells](https://arxiv.org/html/2605.02741v1)): the *Modular Mirage*, files split apart so the structure looks modular while related behaviour stays scattered and the responsibilities are not separated; the *God Class*, logic centralised into one manager component instead of delegated to the components that own it; and *redundant implementation*, the same external interaction rewritten inline at each site rather than held behind one local abstraction.

## Known pitfalls

None recorded. One line per entry: the pattern, how to spot it in a diff, and its origin (the Task or the owner correction it came from). An entry that holds for one repository only names that repository. The Project review proposes entries; where a tool could catch the pattern it proposes a check rule or an import-linter contract instead.

## Do not report

- Anything you cannot show from the code in front of you or from a line of an architecture document, and anything you would have to hedge.
- Another lens's concern: intent, correctness, tests, security, quality, documents.
- A design the documents already accept, however you would have built it differently. This is the main source of false positives for this lens: the documents are the standard, not your taste. Where a document itself looks wrong, raise it as a flag (`judgement`), never as a candidate.
- A shape the Task's own accepted design chose, and a departure the pull request already states under "Departures from the design" with its reason.
- Anything a tool already reports: `lint-imports` on the contracts in `pyproject.toml` forbids Core importing an app and the apps importing each other, and ruff covers style, naming and import form.

Candidates go to the coordinator, which merges and decides (`giving-review` has the procedure).
