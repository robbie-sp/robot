# Knowledge, Evals, Ratchet and Learnings

## Outcome

Robot learns, and the owner can see that it does. A failure or a correction becomes an eval case, and a case is what lets a gate earn trust. The pieces:

- **Evals** hold a verification set per app, in one fixture format, run on demand and on change, with results in `core.db` and recorded as Facts.
- **The Ratchet** promotes a gate after a run of sound outcomes and demotes it on a bad one. It never promotes a gate no case covers (Invariant 3) and never evaluates the platform (Invariant 2). Today every gate sits at the floor because `has_verification_set` returns false.
- **Knowledge** is a separate private repo of markdown. The Knowledge component commits changes with provenance, keeps a search index, and gives a Session only the in-scope pages through a search Tool.
- **The Learnings app** consumes Facts through ordinary Triggers. It proposes Knowledge corrections, Skill changes and new eval cases, and finds issues that repeat across Sessions.
- **Development's verification set** exists, so Development's gates (except `merge_platform_pr`) can ratchet.

This delivers specification Principle 1 ("the system heals and learns") and Principle 2 (earned autonomy), as a mechanism and not an aspiration. Progress is the growth and pass rate of the verification set.

## Scope

**In:**
- **Eval fixture format**. One case is a directory, naming what it covers (a gate, a Skill or a Step), its input, its expected checks, and its origin (the Fact or Note it came from).
- **Where cases live.** A case that tests one Skill sits in that Skill's folder (`skills/<skill>/evals/<case>/`) and changes with the Skill. Every other case sits in the app's `evals/<case>/`.
- **Evals store:** results in `core.db`; running a set records an eval-result Fact.
- **Two kinds of case.**
  - Deterministic cases need no model: a gate's decision, the shape of an outcome, a Skill's required sections.
  - Session cases run a Session on fixture input and grade the result by assertions.
- **The coverage rule:** `has_verification_set(app, gate)` becomes real. A gate is covered when at least one case names it and the latest run passes.
- **Outcome recording at gates:** every change applied, corrected or declined at a gate records an outcome as a Fact, so the Ratchet and Learnings read one signal.
- **The Ratchet:**
  - Promotion after a configured run of sound outcomes, demotion on one bad outcome.
  - Never above the floor without coverage (Invariant 3), and never for pinned gates (Invariant 2).
  - Every change of level is a Fact, and promotion raises an Info Note through the app's Manager.
- **Knowledge repo and component:**
  - Page layout by scope (platform, app, project, subject) and front-matter (scope, provenance, last confirmed, status active, archived or declined).
  - Handling of Knowledge-change Requests, commits with provenance, a search index, and a search Tool limited to a Session's scope.
  - Knowledge changes staged as Deliverables and reviewed in the Inbox.
  - Both repos pushed to private remotes (the Knowledge side).
- **The Learnings app:** manifest, Policy grant of Facts from every app, Triggers, and a Manager role.
  - Proposes Knowledge corrections, Skill changes and eval cases.
  - Finds repeated issues across Sessions.
- **Development's verification set:** cases for its checking and planning, seeded from known failures, then grown by Learnings.
- **Measures** for Monitoring: verification-set size and pass rate per app, the share of review findings that lead to a change, Knowledge proposals accepted and declined, Knowledge past its freshness, the Notes' ignored rate.
- **Open Session capture** of a Knowledge change, using the same Knowledge Request path.

**Out** (with the project that owns each item):
- Monitoring's measure framework and the platform Manager role that raises the Notes: Operations. This brief registers measures on it ("a platform Trigger and a Monitoring measure").
- The automated restore drill, a deferred item that reuses the Evals runner: Operations, after this project.
- The broker and Session profile, and Triggers as data: Core completion. This brief supplies the Knowledge component and its search Tool.
- Evals of Skills beyond Development's: this brief provides the runner, and each Skill's cases arrive with the owning project.
- Development's gates, Steps and agent Manager, which are built: this brief covers only their cases and ratchet.
- Rendering Knowledge pages and proposal Notes richly (A2UI, diffs): Client UI briefs.
- Domain verification sets for scheduler, kid-admin and fitness: Migrating existing robot domains. Each domain app arrives with its set (specification: Evals).
- Resolving the ratchet's signal for silent work, and the meaning of *propose then act*: still open in the specification.
- Narrowing Invariant 2's reach beyond `platform/`: owner decision.

## Depends on

- **Operations** (its Tasks 1–2), for registering measures and raising Notes. Measure Tasks wait; the rest does not.

## Can run in parallel with

- **Core completion.** Evals and the Ratchet touch `platform/core/policy/` and `work/`'s outcome recording, a small overlap with Core's engine Tasks.
- **Operations**, from the start. The measures here wait for its framework.
- **Client UI briefs.** A Knowledge proposal and an eval-case pull request are ordinary Notes.
- Inside this project, two lanes are independent after Task 2: Ratchet (A) and Knowledge (B). Learnings (C) needs both.

## Proposed Tasks

Each one pull request, in order within a lane. Lane A is Evals and Ratchet, B is Knowledge, C is Learnings. Core completion and Operations Tasks are marked as needed.

**Lane A: Evals and Ratchet.** First, because gates cannot rise without it and Knowledge and Learnings need cases to land.

1. **Sorted cases, one format and a deterministic runner.** Every case is in [`apps/development/evals/`](../../apps/development/evals/); the check tests their shape and nothing runs them. It sits first because every later Task writes cases. It depends on nothing and is brought forward into the *Upkeep and quality* Project, in three pull requests:
   1. Move each case that tests one Skill into that Skill's folder; the rest stay. Skills and cases are not rewritten.
   2. Settle the fields, the origin link and a version, and run each case's deterministic part from the check, finding cases in both places without a list to edit. A set for one gate is the proof.
   3. Point [`skill-writing`](../../apps/development/skills/skill-writing/SKILL.md), its testing reference and the app README at the new locations.
2. **Evals store and eval-result Facts.** Results in `core.db` by app, case and run, and a Fact on every run. A `core eval` command runs a set. Needs Task 1.
3. **Coverage rule.** `has_verification_set` reads the store: a gate is covered if a passing case names it. Seeding keeps uncovered gates at the floor. Needs Task 2. This closes Invariant 3.
4. **Outcome recording at gates.** Each gate decision records its outcome (applied, corrected, declined, with the owner's correction text) as a Fact. It reads the existing hold and answer path and changes no autonomy. Independent of Tasks 1–3 and may be built beside them.
5. **The Ratchet.** Promote after N sound outcomes, demote on one bad one, per app and gate. N and the definition of sound are configuration. Pinned gates and uncovered gates are excluded, and every change is a Fact. Needs Tasks 3 and 4. Promotion arrives as an Info Note, once Operations' platform Manager role exists.
6. **Session cases.** A runner starts a Session on fixture input and grades its result against assertions, through the existing Session runner. Triggered on demand and by a change to a Skill or prompt, not on every pull request. Needs Task 2.
7. **Development's verification set, first cut.** Cases for each gate the app declares, seeded from the owner's known corrections (for example, a validate pass the owner overruled), and enough to cover `merge_pr` and the plan gates. Development's gates can then be considered by the Ratchet, which does not evaluate `merge_platform_pr`. Needs Tasks 3 and 6. An app change has that app's cases run before it is offered for merge.

**Lane B: Knowledge.** Can start with Task 2 of Lane A.

8. **Knowledge repo layout and page format.** Create the private repo, the scope folders, the front-matter and a validator, with a short document standard in `AGENTS.md`'s manner. A command lints pages. No Core change.
9. **Knowledge component: Requests and commits.** Handles *change Knowledge* Requests: validates, commits with provenance, and records a Fact. A Knowledge change is a staged Deliverable at its own gate (always ask). Needs Task 8.
10. **Search index and scope.** An index over the pages, and a search Tool that returns only the pages in a Session's scope, which the Session profile reads from the manifest. Needs Task 9.
11. **Archive, decline and freshness.** Archived and declined statuses, "last confirmed", and a measure of pages past their freshness. A declined proposal is not proposed again. Needs Tasks 9 and 10.
12. **Open Session capture for Knowledge, and off-site.** The capture path's Knowledge option uses the Request from Task 9, and the capture path itself is [Client UI: PWA](client-ui-pwa-views-linux.md) Task 13 (Open Sessions). The Knowledge repo is pushed to a private remote. Needs Task 9 and the PWA's Task 13; the push can go ahead alone.

**Lane C: Learnings.** Needs Lanes A and B.

13. **Learnings app skeleton.** Manifest, State, Policy granting its Facts from every app, and a Trigger on outcome, failure and decline Facts. It records what it sees and proposes nothing. Needs Tasks 4 and 9, and **[Core]** Triggers as data (built), or a code Trigger meanwhile.
14. **Eval-case proposals.** From a declined or corrected outcome, or a failure, the Learnings Manager proposes a new case as a pull request to the owning app, reviewed as a change to that app. Needs Tasks 1, 7 and 13.
15. **Knowledge proposals.** From a correction or capture, it proposes a Knowledge change as a staged Deliverable in the Inbox, with provenance. Needs Tasks 9, 11 and 13.
16. **Repeated-issue detection and Skill proposals.** Groups failures across Sessions and proposes a Skill change as a pull request, with the case that would have caught it. Needs Tasks 14 and 15.
17. **Learning-loop measures.** Verification-set size and pass rate per app, proposals accepted and declined, Knowledge past freshness, Notes ignored, registered with Monitoring. Needs **[Operations]** Tasks 1–2 and Tasks 3, 11 and 15.

## Done when

- Every case that tests one Skill is in that Skill's folder.
- The check runs every case's deterministic part, and a new case in either place is picked up without editing a list.
- A fresh Session asked to test a Skill edit writes its scenario in that Skill's folder.
- A gate with no case cannot be promoted, and covered gates can; a test shows the Ratchet refusing both an uncovered gate and `merge_platform_pr`.
- Development's verification set exists and passes, and one of its gates has been promoted by the Ratchet from real outcomes, with the change in History.
- A failing change to a Skill or prompt shows a failing case before it merges.
- A Session on a task reads a Knowledge page through the search Tool, a page outside its scope is absent, and a Knowledge change reaches the Knowledge repo only through an Inbox gate, with provenance.
- A declined Knowledge proposal is not proposed again.
- An owner correction at a gate leads, with no manual work, to a proposed eval-case pull request, and a repeated failure to a Skill-change pull request.
- Monitoring shows verification-set size and pass rate per app, and a regression raises a Note.

## Risks and open questions

- **Borderline cases.** The `validate-*` and `manager-*` cases cover a Step or a Manager's move as much as a Skill. Task 1 decides for each whether it tests that Skill alone.
- **A case's shape.** `kind` decides which checks a case's fields get, across four shapes. Task 1 settles how shape is told, with no field that repeats where a case sits.
- **Fixed case paths.** Development's case tests name `apps/development/evals/` and some list cases by name. Task 1 replaces both with discovery.
- **A run can read its expected result.** A case in its Skill's folder is inside what a test run of that Skill loads. Task 1 keeps `evals/` out of the copy a run uses.
- **Which cases count towards a gate.** A Skill test runs without the Step's prompt and context, so it says little about a gate. Tasks 3 and 7 decide which cases make up a verification set.
- **Which cases Session runs read.** Task 6 decides whether its runner reads the cases in Skill folders as well as the app's.
- **Sound outcomes are subjective.** Whether a run is sound (merged without edit, owner approved, not corrected later) needs a definition, and silent work has no owner signal (specification open question). Mitigation: start with owner-visible gates only, keep the thresholds conservative, and make demotion immediate.
- **Cases may cover little.** A one-case set satisfies Invariant 3 in letter, not in spirit. Mitigation: coverage is a floor; the Ratchet's run length and the measure of cases per gate are the real bar, and the owner reviews every case as a pull request.
- **Model-graded cases are noisy and costly.** Mitigation: prefer deterministic assertions, run Session cases only on change or on request, record their cost in the Ledger and set a spend expectation in Monitoring.
- **Learnings runs away.** Too many proposals break Principle 4, and an agent learning from unreviewed text is a poisoning route (trust, Invariant 4). Mitigation: it reads Facts, never raw material above its trust threshold, proposals pass an ordinary gate that starts at always-ask, and declined ones are remembered.
- **Learnings' own gates.** Its proposals are not platform changes, so they could ratchet; but it needs a verification set itself before that. Decide with the first Learnings cases that it stays at the floor until it has one.
- **Invariant 2's reach.** The Ratchet, Policy and the Evals store are governing parts, so merges here are always-ask. The Skill and prompt changes the Learnings app proposes sit under `apps/`, where only manifests are pinned.
- **Knowledge growth and search.** Small repos need no index at first. Mitigation: ship Task 10 with plain text search, and add semantic search only on evidence.
- **Personal data in Knowledge.** Pages are personal and Sessions read them. Scope is applied by the search Tool, but an agent's shell can read the checkout, so its location (Decision 11) decides what a Session can reach, and the scope declaration in each manifest needs review. The remote and its encryption are the owner's decision (see Operations' off-site choice).
- **Fixture format lock-in.** Cases will accumulate. Mitigation: a short format, a version field, and a migration command in Task 1.
- **Where Knowledge lives on rob-mini.** The component needs a checkout outside the worktrees and the monorepo, owned by Core's user. Decide in Task 8.
