---
name: receiving-review
description: How to act on review findings, owner comments and failing checks - verify, fix in order, and answer every item with evidence. Load when a change comes back with findings, comments, feedback or a failing check.
---

Findings come from `giving-review`; this is how to answer them.

1. **Collect every item** before changing anything: review findings, owner comments on the pull request, owner `feedback`, failing checks. List them.
2. **Restate each in one line** after reading it fully. If one is unclear, choose the likeliest reading within scope, write the reading down and flag it (`judgement`). Stop only if no reading lets the Step finish.
3. **Check each against the code** before acting (`rg` for the claim), then classify:
   - Right: fix it.
   - Already true: answer with where.
   - Wrong or out of scope: answer with the reason, or flag it if it is beyond the Task.
   - A review finding never outranks the owner. If a finding contradicts the owner's `feedback` or comments, do not act on it: keep the owner's change and explain why in your summary.
   - An owner's request is checked like any other item, because an owner can be wrong. If you agree, do it, and record it in the design section if it changes the plan. If you disagree, push back: state the disagreement and its reason, with evidence, in the summary as a discussion opener. If the request is harmless and reversible, do it as asked and record the objection. If doing it would break something or contradict the specification, do not do it: end with `needs_input` and a `question` that sets out the disagreement and the options.
4. **Fix one item at a time**, in order: blocking, simple, then complex. Each behaviour fix starts with a failing test (`test-first`). Run the check after the set, as `verification` says.
5. **Answer every item**: in the pull request as `pull-request` says, and in the summary. State what changed, or why not. State the fix or the reason; do not open with agreement or thanks.
6. **Mark an item addressed only with evidence**: the commit or line, and the result of the check.
