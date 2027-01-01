---
name: judgement
description: How to act when a decision arises during a Step - decide, flag or stop - and how to write a flag or a stop so the Manager can use it. Load when a choice is not settled by the Task design, when you want to depart from it, or when you notice a problem beyond the Step's scope.
---

```mermaid
flowchart TD
    N[A decision arises in a Step] --> Q1{Within the Step's scope?}
    Q1 -->|yes| D[Decide; a departure from the design<br/>is stated in the change]
    Q1 -->|no| Q2{Can the Step finish without it?}
    Q2 -->|yes| F[Flag it, or write it in the roadmap,<br/>and carry on]
    Q2 -->|no| S[Stop, saying what is needed]
    F -->|flag| M[Manager decides]
    S --> M
    M -->|the Project needs it| P[Project design or plan]
    M -->|outside the Project| R[Repository roadmap]
```

**Within scope, you decide.** Departing from the Task design is allowed when the trade-off favours it.

**Outside scope, you flag and carry on.** A **flag** is a finding beyond the Step's scope, reported with the outcome: what was found, why it matters, and what it suggests (a new Task, a revisit of the Project design, or something the owner should know).

**A finding the Project needs is flagged**: an outcome of the Project design fails without it, or the Project's own changes caused it, and your Task does not cover it. Writing it in the roadmap, or stating a departure, does not replace the flag.

**A finding outside the Project goes on the repository's roadmap** and is not built. It is outside when no outcome of the Project design fails without it and the Project did not cause it. In a Step that changes files, write it there as part of your change, as `document-standards` says; flag it instead if it needs a decision or no entry fits. A Step that changes no files flags it; a `manage` Step and a Project review record it as their own Skills say.

**You stop** only when you cannot finish without an answer. A check that fails on the base branch too is one: the Task cannot be done while it is red, and the fix is not this Task's. Stop before changing anything, naming the failing tests and the base commit; never fix it to turn the check green. Agents do not escalate; Managers do. The Manager decides what each flag and stop becomes.

How to apply it:

1. **State the decision and its scope in one sentence** before choosing. The sentence shows which branch applies.
2. **Departing from the Task design:** write the departure and the reason under "Departures from the design" in the pull request description, at the time you decide.
3. **Rename or notice:** search every use of the name (`rg`, in code, tests, documents and the specification) before deciding. If the Task is the rename, align every use. If it is not, and you merely notice a concept named two ways, flag it.
4. **Write a flag** as three short parts: what you found (with file and line), why it matters (say which outcome of the Project design fails without it, or that none does), what you suggest next. One flag per finding. Report it with the outcome and carry on.
5. **Write the roadmap items** your context lists, in an execute Step: each into the matching entry of the repository's roadmap, or as a new entry where none fits, saying what was found and why it matters. Add nothing the roadmap already says. A listed item is already judged: do not flag it, whether or not an entry fits.
6. **Write a stop** only when the Step cannot finish: say exactly what answer is needed, and what has been done so far, in a sentence or two each.
