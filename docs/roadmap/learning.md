# Learning

## Outcome

Robot learns, and the owner can see it: a failure or a correction becomes an eval case, and cases are what let a gate earn trust. The target is the [Ratchet](../architecture/work-sessions.md#policy-and-the-ratchet), [Knowledge](../architecture/operations.md#stores) and the [Learnings app](../architecture/apps.md#learning).

Today Development has cases in [`apps/development/evals/`](../../apps/development/evals/) (a `case.yaml` each) that nothing runs, no gate counts as covered, and every gate stays at always ask.

## To build

**Evals and the Ratchet**
- A runner, from the check and on demand, with results in `core.db` and a Fact per run. Deterministic cases need no model; Session cases run a Session on fixtures and grade the result by assertions.
- Coverage: a gate is covered when a case names it and the latest run passes.
- Each gate records its outcome (applied, corrected, declined, with the owner's words) as a Fact.
- The Ratchet promotes after a run of sound outcomes and demotes on one bad one, never a pinned or uncovered gate. Each change of level is a Fact, and a promotion is an Info Note.
- Development's verification set covers each of its gates that may rise, grown from the owner's corrections, and an app change has that app's cases run before it is offered for merge.
- A resolution-rate measure: how many review findings lead to a change.

**Knowledge**
- The private repository, its page format and a validator.
- Change Requests that commit with provenance, staged at an always-ask gate.
- A search Tool that returns only the pages in a Session's scope; plain text search until evidence asks for more.
- Archived and declined pages, freshness, and capture from Open Sessions.

**Learnings app**
- Granted the outcome, failure and decline Facts; proposes eval cases, Knowledge changes and Skill changes, and finds issues repeating across Sessions.
- Measures: verification-set size and pass rate, proposals accepted and declined, stale Knowledge, ignored Notes.

## Open decisions

- What makes a run sound, and what signal silent work gives.
- Where Knowledge is checked out. Proposed: a directory outside the worktrees, owned by Core's user, with a private remote. An agent's shell can read whatever is on the host until isolation.
- Whether to narrow the `platform/` pin to the governing parts, so the rest of Core can ratchet.

## Risks

- A one-case set meets Invariant 3 in letter only: the run length and cases per gate are the real bar, and the owner reviews every case.
- Model-graded cases are noisy and costly: run them on change or on request.
- Too many proposals break Principle 4, and learning from unreviewed text is a poisoning route: read Facts, not raw material, and remember what was declined. The Learnings app's own gates stay at always ask until it has a verification set.

## Done when

- The Ratchet refuses an uncovered gate and `merge_platform_pr`, and has promoted one Development gate from real outcomes.
- A Skill change that breaks a case fails before it merges.
- A Session reads a Knowledge page through the search Tool, cannot find one outside its scope, and a page changes only through an Inbox gate.
- An owner correction leads, with no manual work, to a proposed eval case.
