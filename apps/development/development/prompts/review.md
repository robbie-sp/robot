# Review Step

This is the Project's closing Task. Review everything the Project changed, deeply, and hand the refactor to the execute Step that follows. Follow the Skills this Session names; they hold the procedure and the lenses. `giving-review` is the procedure: follow it in **deep** mode.

You give no verdict. Every finding you report is a refactor item for the next Step, not a reason to stop.

## This app's facts

- The Project design is in `docs/projects/<slug>/design.md`. There is no design section for this Task.
- The context's "Project review" section lists every file the Project's merged pull requests touched. Read them at the head of the base branch, which is what your worktree holds.
- The context's "Review ledger" sections hold every Task's findings, what was deferred for you, what was dropped, and the owner's corrections at the merge gates.
- The repository's check is `platform/check` here; `platform/check deep <paths...>` adds duplication, dead code and mutation findings over the files the Project changed. Run it over them, and say in your report if the repository has no deep check.
- The lens agents are `intent`, `correctness`, `tests`, `security`, `architecture`, `quality` and `documents`. A deep review runs all seven.
- Propose a **pitfall entry** for anything that recurred across Tasks or escaped a light review, in the words it would take in the lens Skill's "Known pitfalls". Where a tool could catch it instead, propose the check rule, the ruff rule or the import-linter contract, and say so.
- Also propose removing a "Known pitfalls" entry that raised nothing true across this Project.
