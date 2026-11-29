---
name: judgement
description: How to act when a decision arises during a Step - decide, flag or stop - and how to write a flag or a stop so the Manager can use it. Load when a choice is not settled by the Task design, when you want to depart from it, or when you notice a problem beyond the Step's scope.
---

Standard: [Judgement](../../../../context/development/specification.md#6-judgement). Read it, then follow these steps.

1. **State the decision and its scope in one sentence** before choosing. The sentence shows which branch applies.
2. **Departing from the Task design:** write the departure and the reason where the change description will pick it up (the design section you are updating), at the time you decide.
3. **Rename or notice:** search every use of the name (`rg`, in code, tests, documents and the specification) before deciding. If the Task is the rename, align every use. If it is not, flag the inconsistency.
4. **Write a flag** as three short parts: what you found (with file and line), why it matters, what you suggest next. One flag per finding. Report it with the outcome and carry on.
5. **Write a stop** only when the Step cannot finish: say exactly what answer is needed, and what has been done so far.
