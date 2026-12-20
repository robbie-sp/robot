---
name: receiving-review
description: How to answer review findings, owner comments and failing checks - verify each against the code, fix in order, and answer every one with a disposition and evidence. Load when a change comes back with findings, comments, feedback or a failing check.
---

Findings come from `giving-review`; this is how to answer them. **One answer per item, and no item without one.** An item left unanswered fails the Step.

1. **Collect every item** before changing anything: review findings, owner comments on the pull request, the owner's `feedback`, a merge error, guidance, answers to questions you asked, failing checks. List them.
2. **Restate each in one line** after reading it fully. If one is unclear, choose the likeliest reading within scope, write the reading down and flag it (`judgement`). Stop only if no reading lets the Step finish.
3. **Check each against the code** before acting (`rg` for the claim). A finding is a claim, not an instruction: refuting a wrong one is as much the work as fixing a right one.
4. **Give each item one disposition**, with the evidence for it:
   - **`fixed`** — it was right. Evidence: the commit, and the check's result.
   - **`already_true`** — the code already did this. Evidence: the file and line that shows it.
   - **`rejected`** — the finding is wrong. Evidence: what in the code disproves it. This is the answer that keeps the ledger honest, so give it rather than making a change you do not believe in.
   - **`flagged`** — real, but beyond this Task, including one whose fix needs a change outside the Task's scope. Write the flag as `judgement` says and answer the item with it, and make no change.
5. **A review finding never outranks the owner.** If a finding contradicts the owner's `feedback` or comments, do not act on it: keep the owner's change, answer the finding `rejected`, and say why in your summary.
6. **An owner's request is checked like any other item**, because an owner can be wrong. If you agree, do it, and record it under "Departures from the design" in the pull request description if it changes the plan. If you disagree, push back: state the disagreement and its reason, with evidence, in the summary as a discussion opener. If the request is harmless and reversible, do it as asked and record the objection. If doing it would break something or contradict the specification, do not do it: end with `needs_input` and a `question` that sets out the disagreement and the options.
7. **Fix one item at a time**, in order: blocking, simple, then complex. Each behaviour fix starts with a failing test (`test-first`). Run the check after the set, as `verification` says.
8. **Answer every item where it was raised too**: in the pull request as `pull-request` says, and in the summary. State the fix or the reason; do not open with agreement or thanks.
