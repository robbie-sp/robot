---
name: correctness
description: "What to look for when reading code for logic errors, edge cases, error paths and callers of a changed interface. Load when writing code with behaviour, and when reviewing a change for correctness."
---

One lens: does the code do what it says, and nothing else. `code-standards` holds the standard; this is what to read a diff for. Each candidate names the file, the line and the lines that show it.

## What to look for

1. **Logic errors.** Trace each changed function once with a concrete value. Read every condition for sense: an inverted test, `and` where `or` belongs, a comparison one step out, a loop or slice bound off by one, a variable set in one branch and read in another.
2. **Edge cases.** For each loop, index, slice, sum and division, ask what empty, one element, the first and the last element do, and what the zero, negative and maximum value do. The question is what the code returns there, not whether it raises.
3. **Time, order and repetition.** Find every clock read, timezone, timeout, sleep, retry and anything two Sessions or Tasks touch at once, and ask what happens when it runs twice, runs late, or runs out of order. A retry over a non-idempotent step is a finding.
4. **Error paths.** Follow each `raise` to who handles it and each `except` to what it hides: the caller learns of the failure, the partial state it leaves is consistent, and the message says which input failed. A swallowed or rewritten error is a finding.
5. **Every caller of a changed interface.** `rg` the old name, the removed or reordered parameters and the changed keywords across code, tests and documents. Every call site matches the new shape, and each one that relied on a default whose meaning changed is checked.
Seeded from two public lists, distilled: generated code miscounts boundaries, inverts conditions and mishandles the error case ([taxonomy of LLM-generated Python](https://arxiv.org/abs/2503.06327), Errors and General Logic); a reviewer asks first whether the code does what it intends, edge cases and concurrency included ([Google eng-practices](https://google.github.io/eng-practices/review/reviewer/looking-for.html)).

## Known pitfalls

- **Check script:** a new prerequisite for the tests (an install, a build) belongs in a shared step that every part running pytest calls (`tests`, `deep`), not only in `check_tests`. Spot it: a prerequisite called from one part while another part also runs pytest. Origin: the extensions install, Project robot-small-fixes.

One line per entry: the pattern, how to spot it in a diff, and its origin (the Task or the owner correction it came from). The Project review proposes entries; where a tool could catch the pattern it proposes a check rule instead.

## Do not report

- Anything you cannot show from the code in front of you, and anything you would have to hedge.
- Another lens's concern: tests, security, architecture, quality, documents, intent. A missing or weak test belongs to the tests lens (`test-first` holds the cycle).
- Style, naming, formatting, typing and import boundaries.
- A hypothetical state no caller can reach.
- Anything a tool already reports: ruff, pyrefly, import-linter and pytest run over every change.

Findings go to the coordinator, which merges and decides (`giving-review` has the procedure).
