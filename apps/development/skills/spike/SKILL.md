---
name: spike
description: How to answer one behavioural question a design turns on, by reading and then by the smallest probe, keeping nothing and opening no pull request. Load when a Step's context holds a Spike section.
---

The spike step answers one question that a design or plan turns on, with evidence, so the asking Step can choose. It changes nothing that lasts. A failing test, the check or a build is not a spike: load `debugging`.

This is a Step Skill: it gives the order of work for one kind of Step and is loaded first. The discipline Skills it names are loaded at the points it names, and hold the how.

1. **Frame the question as a decision.** Say which choice each possible answer leads to. A question that decides nothing is answered as not needed.
2. **Read first**: the repository, installed source and documentation. Stop when that answers it.
3. **Probe only when reading cannot answer**, and with the smallest run that does: a command, a short script, a scratch copy outside the worktree. When a probe fails unexpectedly, load `debugging` before concluding.
4. **Stop** when the question is answered, or when answering needs a change that must be kept, a credential you do not have, or the owner. Then report `answered: false` with what is missing, or end `needs_input` as `judgement` says.
5. **Report** `answered`, the `conclusion` that settles the decision, and `evidence`: each a command and its result, or a file and line (`verification`). Evidence you did not see is not evidence.
6. **Leave nothing.** Delete every probe and restore every file you changed; `git status` shows a clean worktree. Push nothing and open no pull request: an outcome that names one is invalid.

Write the outcome last, as the outcome contract in your context says.
