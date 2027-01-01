---
name: judgement
description: How to act when a decision arises during a Step - decide, flag or stop - and how to write a flag or a stop so the Manager can use it. Load when a choice is not settled by the Task design, when you want to depart from it, or when you notice a problem beyond the Step's scope.
---

```mermaid
flowchart TD
    N[A decision arises in a Step] --> Q1{Within the Step's scope?}
    Q1 -->|yes| D[Decide; a departure from the design<br/>is stated in the change]
    Q1 -->|no| Q2{Can the Step finish without it?}
    Q2 -->|yes| F[Flag it and carry on]
    Q2 -->|no| S[Stop, saying what is needed]
    F --> M[Manager decides]
    S --> M
```

**Within scope, you decide.** Departing from the Task design is allowed when the trade-off favours it.

**Outside scope, you flag and carry on.** A **flag** is a finding beyond the Step's scope, reported with the outcome: what was found, why it matters, and what it suggests (a new Task, a revisit of the Project design, or something the owner should know).

**A finding about unbuilt work** that the repository's roadmap has an entry for is written into that entry as part of your change, not flagged; flag it if it needs a decision, if no entry fits, or if your Step changes no files.

**You stop** only when you cannot finish without an answer. A check that fails on the base branch too is one: the Task cannot be done while it is red, and the fix is not this Task's. Stop before changing anything, naming the failing tests and the base commit; never fix it to turn the check green. Agents do not escalate; Managers do. The Manager decides what each flag and stop becomes.

How to apply it:

1. **State the decision and its scope in one sentence** before choosing. The sentence shows which branch applies.
2. **Departing from the Task design:** write the departure and the reason under "Departures from the design" in the pull request description, at the time you decide.
3. **Rename or notice:** search every use of the name (`rg`, in code, tests, documents and the specification) before deciding. If the Task is the rename, align every use. If it is not, and you merely notice a concept named two ways, flag it.
4. **Write a flag** as three short parts: what you found (with file and line), why it matters, what you suggest next. One flag per finding. Report it with the outcome and carry on.
5. **Write a stop** only when the Step cannot finish: say exactly what answer is needed, and what has been done so far, in a sentence or two each.
