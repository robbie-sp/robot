# Development app to target state

## Outcome

The owner states a goal and Development carries it through every layer of the target process ([Development architecture §2](../../context/development/architecture.md#2-steps-and-gates)): Project design, Project plan, then per Task design, plan, execute, validate and merge, then Project validate. Each layer stops at its own gate, and the owner reviews documents as rendered Notes. Those documents are kept by Development, versioned and read in the client, and never added to the repository being changed. A Manager agent judges what each outcome, flag, check result and pull-request item leads to. Tasks stack, so work does not wait on review. Once the branch-per-Project question is decided, the owner can review at the Project level.

Today (platform architecture §24, checked against `apps/development/`):

- The manifest lists `project_steps: [design, plan]`, and `build` has Steps `design, plan, execute, validate`, each of the first two with a gate.
- Working documents are kept by Development as versions in its State (the text, state and Step in one row), and shown on the Project and Task pages. The design and plan Steps write their document to their Session's output, and execute states departures in the pull request, so no pull request carries a design. The Task design and Project design Steps are built; the diffs and rendering between versions are not.
- The Manager is fixed code in `development/manager/` and judges what outcomes lead to; Core runs the sequence.
- Outcomes carry no flags, and check results are not read.
- Tasks do not stack.
- Notes render plain markdown.
- Sessions load no Skills.
- `apps/` merges go through `merge_pr`.

## Scope

**In:** the §24 "Development short of its architecture" items, plus manifest-driven sequencing and the `apps/` merge pin.
- The Steps Project design, Task design and Project validate, and their gates `accept_project_design`, `accept_task_design` and `accept_project`.
- The manifest declaring the Step sequence and gates, with Core running it.
- The outcome schema with flags, the stop, and the verdict.
- Check results read from the GitHub channel.
- Stacked Tasks.
- Working documents kept by Development, outside the target repository: a separate, versioned document per Project design, Task design and Task plan, replacing the single `design.md`, and read in the client.
- Notes that render the document, diagrams and screenshots.
- A merge Note that carries the validate report.
- The agent Manager: its instructions, its Triggers on Facts, and fixed-code Note raising.
- Sessions loading Development's Skills, with the thin prompts.
- The decision on a branch per Project (architecture §10).
- The decision on `apps/` merges.
- The shared domain-request vocabulary in `apps/shared/` (Task 14).

**Out:**
- The Skills themselves and the check script: [Standards and Skills foundation](standards-and-skills-foundation.md). This brief wires them into Sessions and cuts the prompts (Task 11).
- The Session profile, the capability broker and the Skills restriction: Core completion (sessions, sources and state).
- Rendering of A2UI Views, and how a Note's rich body is drawn: the Client UI briefs. This brief defines the content only.
- Evals for Development's gates and the ratchet: Knowledge, Evals, Ratchet and Learnings.
- Absorbing flags automatically: deferred (platform architecture §7).
- Deploy gating: Operations.
- Migration of domains: its own brief.

## Depends on

- **Standards and Skills foundation.** The Step Skills must exist before Steps are wired to them. The Skill layout and the Step Skills are its Tasks 4, 9 and 10.
- **Core completion (sessions, sources and state)**, for two items only: a Session loading exactly the named Skills, and Core running manifest-declared sequences. Those Tasks are marked **[Core]** and held until the Core brief lands them. The rest can start on today's Core.

## Can run in parallel with

- Core completion, for everything not marked **[Core]**.
- Operations.
- Knowledge, Evals, Ratchet and Learnings: its cases are written against Development's gates as they appear.
- The Client UI briefs, once the Note body format is agreed (Task 8 below).

These Tasks touch `apps/development/` mostly, so they do not conflict with Core work in `platform/`, except the **[Core]** Tasks.

## Proposed Tasks

Each one pull request, in order. **[Core]** marks work that needs Core changes from the Core completion brief (Task 13 may also touch the Platform app and front door brief, for the Project-level review).

1. **Outcome schema: flags, stop and verdict.** A typed outcome with `flags` (what, why it matters, suggestion), `stop`, and the validate verdict with findings. Core's outcome reader stays untouched if it can take the app's schema; otherwise **[Core]**. Every flag becomes a Note for now (specification §6). It lands first because later Steps report through it. [Agentic review](../../context/development/architecture.md#4-sessions-and-skills) delivers the flags (including `steer`), the verdict and the structured findings; this Task keeps `stop`.
2. **Check results and pull-request items read.** The GitHub reader emits check results (pass, fail, conflict) as Facts, alongside comments, reviews, merges and closes. The Manager sends each failing check back to execute with the items to answer, and the check output goes into the execute context. Sources live in Core; this only extends Development's reader (architecture §6). It comes second because it needs the outcome schema to report what was answered.
3. **Working documents in Development.** Move working documents out of target repositories (architecture §5):
   - Store each version as an artifact, indexed in Development's State.
   - Planning Steps write their document to their Session output instead of committing it. Execute stops editing the design and states departures in the pull request.
   - Context assembly hands each Step the accepted versions read-only.
   - The Project and Task pages in today's client list each document's versions and show them as markdown. Rich rendering is Task 8.
   - The owner's pi sessions (implementation decisions §3) read and propose documents through Core.
   - The closing Task stays, as `project_review` from [Agentic review](../../context/development/architecture.md#4-sessions-and-skills). Only its removal of the Project's design files goes. Each Task's change keeps the long-lived documents current, as the standards already require, and Project validate checks it from Task 7 on.
   - Each `docs/projects/<slug>/design.md` is imported as its Project's accepted Project design, and the folder is removed in the same pull request. The root README's `docs/` row follows.

   Naming, indexing and how the owner's sessions reach Core are decided here (architecture §9). It needs nothing from Tasks 1 and 2, so it can go first. Until it lands, every Project adds design files to its repository and then removes them. It precedes the new Steps, which write their documents this way.
4. **Task design Step and gate.** Add the Step and `accept_task_design` to the `build` Task type, ahead of Task plan, with the Step Skill `task-design`. Feedback at the gate repeats the Step. The manifest declares the order and Core sequences it. Built.
5. **Project design Step and gate.** Add `accept_project_design` with the Skill `project-design`. A Project starting from a captured design still runs it (architecture §2). A changed design triggers a Project plan Step. Tasks may no longer exist without a Project in Development. Built: Core gained two generic manifest keys, `project_gates` (the gate that accepts a Project Step) and `tasks_need_project` (Core refuses a Task with no Project from that app), and Development sets both.
6. **Manifest-driven Step sequencing.** Core runs the manifest's declared Steps and gates; the Manager only judges what the outcomes lead to. Needs the Core brief's engine work (§24 "Manifest Steps are checked, not driving"). Development's side was the manifest and removing the sequencing code from its Manager. Built: Core's Sequencer did the running; Development's side was the manifest's `steps` and `gates`, `Manager.judge` and `input_for`, a test tying declared kinds to judged kinds, and the removal of the one helper left over.
7. **Project validate Step and `accept_project`.** The Manager recognises when the last build Task is done and no flag is open, and starts Project validate (the `validate` Skill in whole-Project mode). It checks the implementation against the Project design and the long-lived documents against the implementation. A failure becomes a new Task through a Project plan Step. Acceptance ends the Project. A Project with an unanswered flag is not validated. Built: it starts after the closing Task is done, not after the last build Task, since the closing Task refactors and only a check after it sees what ships; it needs no Core change, only `validate` in `project_steps` and `project_gates`.
8. **Notes with rendered documents.** A Review Note carries the document with diagrams, images and mockups rendered; a merge Note carries the description, screenshots, validate report, a link to the accepted Task design and the diff link (architecture §7). The merge Note's review sections come from [Agentic review](../../context/development/architecture.md#4-sessions-and-skills). This defines the Note body content so the Client UI can draw it; the drawing belongs to its brief. Screenshot storage is decided here, with the Standards Playwright convention (its Task 12).
9. **Stacked Tasks.** The next build Task starts on a branch built on the previous one. When the base merges, the Task above is rebased; a conflict goes to execute. When a Task beneath is abandoned, the Manager decides for each Task above: rebase, re-plan or abandon. Uses the pull-request management Skill from Standards (its Task 8).
10. **Agent Manager.** Replace fixed-code judgement with a Manager Session started by Triggers on Facts: Step ended, verdict, flag, gate answered, pull-request item arrived, Project quiet. Its instructions live in `apps/development/`. Note raising for a held Request stays fixed code. It uses the Core Session profile and comes after Tasks 1–9 so that it learns the full set of outcomes. There is no fixed-code fallback: a Manager that cannot judge asks the owner. Needs Triggers as data from the Core brief **[Core]**, or declares them in the manifest as today.
11. **[Core] Sessions load Development's Skills; prompts go thin.** This is the one place the thin prompts are built (Standards Task 11 moved here). The Session profile (built in Core completion) is the Session profile (Skills plus the repository's `AGENTS.md`, nothing else from the machine). This Task names the Skills each Step loads and cuts each prompt to unattended rules, Step context, the outcome contract and the Step Skill's name. This closes the Skills item of §24. It builds on the Session profile. [Agentic review](../../context/development/architecture.md#4-sessions-and-skills) does this for validate and execute; this Task covers the planning Steps.
12. **[Core] `apps/` merge pin.** Decide whether an app's manifest Policy, capabilities and Manager changes are pinned always-ask, as architecture §19 (Invariant 2) and §11 require, and implement it. Core derives the gate from the changed files, so the change is small. The decision is the owner's; see the risks and the [roadmap overview](README.md#decisions-for-the-owner).
13. **Branch per Project (decision, then build).** An owner decision first, recorded in the design (architecture §10). If accepted: Task pull requests merge into a Project branch under a gate that can ratchet, and one Project pull request reaches the base at the pinned gate. Execute and stacked Tasks then target the Project branch. It changes where everything merges, so it follows the others, apart from Task 14, which has no dependencies and can go first. If declined, the Task is removed and Invariant 2's reach (platform architecture §23) is left to Core.
14. **Shared domain-request vocabulary.** Create `apps/shared/` with the vocabulary file for domain requests (specification: apps' offered requests), seeded with the entries the domains need first (*a dated commitment exists*, *a week of sessions is proposed*), and the rule for adding one. No dependencies, so it goes early; Platform app Task 2 and Migration Task 1 build on it. It is numbered 14 so earlier numbers hold.

### Shortcut coverage

| Shortcut (platform architecture §24) | Closed by |
|---|---|
| `design.md` in the target repository, edited by execute | 3 |
| Outcomes carry no flags | 1 |
| Check results are not read | 2 |
| Project design, Task design and Project validate missing | 4, 5, 7 |
| Notes render plain markdown | 8 |
| Tasks do not stack | 9 |
| Manager is fixed code | 10 |
| Sessions load no Skills | 11 (with Standards 4 and the Session profile) |
| Manifest Steps are checked, not driving | 6 |
| `apps/` merges go through `merge_pr` | 12 |
| Tasks may exist without a Project | 5 |

Development architecture §2 is covered by Tasks 4–7, §5 by 3, §3 by 10, §6 by 2 and 9, §7 by 8, and §10 by 13 (branch per Project) and 12 (`apps/` pin).

## Done when

- A new Project runs from an owner's goal through Project design, plan, per-Task design, plan, execute, validate and merge to Project validate, with an owner gate at each layer and no manual sequencing.
- No Step commits a working document to a repository. The owner reads every version of each document in the client, and a merge Note links the accepted Task design beside the diff.
- A Step's outcome with a flag becomes a Note, and a Project with an open flag cannot reach Project validate.
- A failing check or a review comment reaches the next execute Step as input.
- Two Tasks stack, the lower merges, and the upper is rebased automatically.
- The owner reads a design as a rendered Note, and a merge Note shows screenshots and the validate report.
- Development's Sessions load only its Skills; the prompts name a Step Skill and carry no procedure.
- The Manager is an agent, with the old logic gone.
- The §24 "Development short of its architecture" and "Manifest Steps" items can be deleted from platform architecture, as can the `apps/` merge item once pinned. Architecture §10's first question is answered and removed.

## Risks and open questions

- **Core dependency.** Tasks 6, 11 and 12 and parts of 1 and 10 need Core work. If the Core brief is late, they slip and the rest can still proceed. The overview should order the Core Tasks they need early.
- **Migration mid-flight.** Moving working documents while Projects are running, including this one, could strand them. Mitigation: Task 3 imports every `docs/projects/` folder as an accepted version in the same pull request that removes it, so context assembly reads only from Development afterwards.
- **The record outside git.** Working documents no longer have git history or a remote. Until Operations Tasks 7–8 put backups off-site, the local backup is their only copy.
- **The owner's sessions.** The owner's pi sessions run outside Core. If reaching Core from them is awkward, the owner's own design work loses its home. Task 3 settles this before removing the folders.
- **Agent Manager risk.** Judgement by an agent can loop (execute, fail, execute) or drop a flag. Mitigation: keep the retry limits and `on_failure` in the manifest as code, route every Manager move through a Decide Note the owner approves, never loop unseen, and cover its decisions with eval cases from the Evals brief.
- **Cost and latency.** Two more Steps per Task and a Manager Session per Fact raise spend. Monitoring and the Ledger from Operations should measure this. The Manager should start only on Facts that need judgement.
- **Branch per Project.** It trades a long-lived branch and a large final review for owner attention. It may be better to defer until Projects show the Task-by-Task review is the bottleneck. The owner decides before Task 13.
- **`apps/` pin.** Pinning every `apps/` change would make Skill and prompt tweaks always-ask and block the ratchet for Development itself (§19, §23). Narrow it to manifest Policy, capabilities and Manager changes. The owner decides in Task 12.
- **Stacked rebases.** Conflicts across stacked Tasks may need more than an execute Step. Mitigation: start with a depth of two.
- **Screenshots.** Where they are stored and how Notes link to them depends on the Standards Playwright convention and the Client UI.
- **Test isolation (follow-up, outside this roadmap).** `test_harness_normal_session` fails when `ROBOT_SESSION_ID` and `ROBOT_STEP_ID` are set in the environment, as in a Development Session, because they leak into the test. The owner asked for a Task in a new Project `robot-fixes-nov`. It is not part of this brief's Tasks.
