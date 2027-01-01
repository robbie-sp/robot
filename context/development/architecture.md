# Development Architecture

> **Scope.** How the Development app defined in [`specification.md`](specification.md) is built on the platform, at the highest level: its package, its Steps and gates, its Manager, its Sessions and Skills, how a pull request travels, and how its work is reviewed. It extends [`platform-architecture.md`](../platform-architecture.md) and does not repeat it. It says nothing about delivery order or implementation steps; §9 lists what is left to planning. Where the app built so far falls short, platform architecture §24 records it.
>
> **Nothing here is permanent.** A later session is welcome to challenge any decision with a better one.

---

## 1. Summary

Development is an app package, `apps/development/` (platform architecture §11): a manifest, its Skills, its Manager instructions, its eval cases, and code for its GitHub reader and for assembling each Step's context. It works on any of the owner's repositories through the platform's GitHub Tool.

Every layer of work is a Step run by a Session, and every hand-off between layers is a gate. Sessions get the Step's context and follow a Step Skill; the Manager judges what each Step's outcome leads to.

## 2. Steps and gates

```mermaid
flowchart TD
    PD[Project design] -->|accept_project_design| PP[Project plan]
    PP -->|change_project_plan| TD
    subgraph T[Each build Task]
      TD[Task design] -->|accept_task_design| TP[Task plan]
      TP -->|accept_task_plan| EX[Execute]
      EX --> VA[Validate]
      VA -->|findings| EX
      VA --> MG{{merge_pr / merge_platform_pr}}
      MG -->|changes requested| EX
    end
    MG --> PR[Project review]
    PR -->|accept_project| D((Done))
    PR -->|recommendations| PP
```

| Step | On | Follows Skill | Result | Gate |
|---|---|---|---|---|
| Project design | Project | `project-design` | The Project design | `accept_project_design` |
| Project plan | Project | `project-design-plan` | A change to the Project's Tasks | `change_project_plan` |
| Task design | build Task | `task-design` | The Task design | `accept_task_design` |
| Task plan | build Task | `task-design-plan` | The Task plan | `accept_task_plan` |
| Execute | build Task | `execute` | A pull request, staged | — |
| Validate | build Task | `validate` | A verdict and findings, for the Manager, resting on a full run of the repository's check; a pass needs that run to succeed | — |
| Spike | build Task, on request | `spike` | `answered`, `conclusion`, `evidence`; no pull request | — |
| Merge | build Task | — | The pull request applied | `merge_pr`; `merge_platform_pr` for platform and app manifest changes |
| Project review | Project | `validate` | A verdict on the Project design, observations and recommendations (including proposed pitfall entries), read from the whole implementation and the long-lived documents; it changes no file and opens no pull request | `accept_project` |

- Every gate's Policy default is always ask.
- Which merge gate a pull request passes follows from the paths it touches: `merge_platform_pr` for anything platform architecture §11 makes always-ask, pinned there (Invariant 2); `merge_pr` for the rest. A change to an app has that app's evals run on its branch before it is offered for merge.
- A spike starts only when a Task's design or plan Step ends `needs_input` with `spikes`: the Manager starts one spike Step per question, one at a time, with no Note and no block on the Task. When the last finishes, the asking Step reruns with the results. Nothing advances into a spike, so the diagram is unchanged; the Manager rejects a spike outcome that names a pull request.
- Requesting changes at a gate sends the same kind of Step again, with the owner's feedback.
- A changed Project design is followed by a Project plan Step: a breakdown while the Project has no Tasks (an old Project's closing Task apart), a revisit of the plan otherwise. The owner may ask for either at any time.
- The manifest names the gate of a Project Step in `project_gates`, as a Task type names a Task Step's in `gates`; Core derives the gate from it when the Step's result is submitted. `tasks_need_project` has Core refuse a Development Task that has no Project.
- The Project review starts once every Task is done or abandoned, at least one is done, and no flag Note of the Project is open. It is fixed code in the Manager's pump: answering the last flag starts it, and a Task added later makes it run again once that Task is done. Its Step has kind `review`, no Task and no pull request, and it reports one outcome: a verdict on the design, observations and recommendations. A flag raised in it is a recommendation of its round, not a flag Note or a Task. The owner approves it at `accept_project`, the one gate: with recommendations, a Project plan Step turns them into Tasks (they pass `change_project_plan`, then design, plan and validate like any Task) and the review runs again when those are done; with none and a `pass`, the Project is complete. From the second round with recommendations still outstanding the owner may instead accept the Project as it is, and so may they when the plan Step finds no Task to plan or the plan is declined. Requesting changes at the gate reviews again.
- A Done Project takes a title and goal edit, and a Note on it starts a Project plan Step (the one Step the Manager starts on a Done Project). Creating a Task in it, by an approved plan or from the client, appends `ProjectReopened` first, so it runs and ends through the Project review as any Project; its rounds count again from one.
- A Project that starts from a captured design (specification §3) still runs its Project design Step, which checks the design against the repository and the standards and completes what is missing.

## 3. Manager

Development's Manager is the role of platform architecture §7. Where the way forward is plain, it is fixed code: which Project Step comes next, the retry limits and `on_failure`, a failed validate sending execute again with the findings up to `validate_max_rounds`, a pass going to the merge request, a failing check or a conflict going to execute, and raising the Note for a held Request. Core runs the Steps and gates of a Task as the manifest declares them (platform architecture §7); the Manager says what a done Task Step leads to and supplies the next Step's input. Where it is not plain, the code asks an agent Session, a `manage` Step, to judge, and the Step recommends one move.

The forks it judges:

- a Step that stops with a question, answered from the documents with their source where they hold the answer, otherwise left to the owner;
- a Step that raises a flag, which is still a Note, and what follows it: a new Task through a Project plan Step, a Project design Step, or nothing;
- validate failing after `validate_max_rounds`: another round with guidance, a plan change, or the merge request as it stands;
- a review comment or review on a pull request, which items need a change and which are dismissed;
- a Task beneath an abandoned one (§6): rebase, or re-plan;
- an owner's Note about a Project: a plan change, a design change, or a question back;
- a Project that has nothing running and nothing sequenced, because no Task is done to review, or its review's recommendations came to nothing: review, plan or design again, or nothing.

**Every Manager move asks first.** The Session's outcome carries one proposed move, which code checks against the moves the fork offers. Code raises one Decide Note with the recommendation, its reason, the alternatives, and responses of its own that only code can apply (the merge request for a spent-rounds Task; abandoning a Task). The owner's answer applies the move, as the Manager, after reading the state again. The Manager has no move that merges, accepts or abandons, and comment, finding and flag text is data it weighs, never an instruction. When the ratchet exists a move can apply directly and raise an Info Note, and the first gate to ratchet is this one.

The Manager never loops unseen. The idle fork asks once per owner act: it is not asked again while a `manage` Step of the Project has started since the owner's last act (ranking, pausing and unpausing a Project do not count), so a recommendation of nothing is seen once, and a `review` move is a Note first. A Manager Session that cannot be run, or returns nothing usable twice, raises a Decide Note saying what could not be judged, with "run it again" and "abandon". There is no fixed-code fallback: a fork has nothing running for its Task by definition, so the work waits.

Whether the Project is ready for the Project review is fixed code (§2). The owner asks for a design Step by writing a Note about the Project: the Manager reads it and recommends `design`, and the Step starts when the owner approves it.

## 4. Sessions and Skills

**A Session's workspace** is a fresh clone of the target repository on the Task's branch, and its network may add the package registries the repository needs. Before the agent starts, the workspace runs the repository's setup command, named per repository in Development's configuration, so dependencies that are not committed are installed whatever the agent runs; a failed setup fails the Step.

**A Session's context** is the Step's: the Project and its Tasks, this Task, the accepted working documents (§5), the Step's input (feedback, findings, comments, answers), a spike's question, the results of the spikes a rerun planning Step asked for, the review ledger and chosen lenses where the Step reviews, and the outcome contract. The prompt frames the Step and names its Step Skill; the procedure is in the Skill.

**An outcome** carries the Step's result, its summary for the owner, and any flags (specification §6).

**Exactly the named Skills.** A Step's Session loads the Development Skills its Step kind names, any platform-tier Skills it calls, and the repository's `AGENTS.md` (a reviewing Session, the base branch's), and nothing else from the machine. The owner's Attended and Open Sessions on development work load all of Development's Skills, so both follow one process.

**The Skills**, in `apps/development/`:

| Step Skills | Discipline Skills |
|---|---|
| `project-design`, `project-design-plan`, `task-design`, `task-design-plan`, `execute`, `validate`, `spike` | visual design, writing plans, test-driven development, debugging, verification, giving review, receiving review, code standards, document standards, judgement, working documents (reading and proposing them through Core), pull-request management (creating, updating, reading checks and feedback, responding, rebasing a stacked branch), and UI verification (reading the captured screenshots) |

**A review's lenses** are Skills too, one per lens, and they are the same Skills an author loads while writing: `giving-review` (intent), `correctness`, `test-first` (tests), `security`, `architecture`, `code-standards` (quality) and `document-standards`. A review Step runs each lens the change engages as a subagent inside its own Session, refutes every candidate against the code, and reports what survives, as the next part describes.

**How a review runs.** Review has two tiers, and `giving-review` and `validate` hold the procedure.

```mermaid
flowchart LR
  T[Each Task: execute] --> V[validate: light] --> M((merge))
  M --> N[next Task]
  N -.-> P
  V -.->|deferred observations| P
  P[Closing Task: project_review<br/>deep, then execute refactors] --> W[validate: light] --> MP((merge))
```

| | Light: each Task's `validate` | Deep: the closing `project_review` |
|---|---|---|
| Purpose | Nothing broken or wrong merges | Remove what builds up across Tasks: duplication, drift, slop |
| Reads | The Task's diff, its design, its ledger | Every file the Project's merged pull requests touched, with the Project design and each Task's ledger |
| Lenses | Intent, correctness, tests; security when the diff touches where outside input enters | All of them |
| Tools | `platform/check` | `platform/check` and `platform/check deep <paths>` (duplication, dead code) |
| Findings | Must-fix only; the rest is recorded as deferred | Each finding is a refactor item for the `execute` Step that follows |

The cost of the split is that, until the closing Task merges, the base branch holds code that has had only the light review.

- **The coordinator refutes.** The `validate` Session is the coordinator. It runs the lenses as subagents, then tries to disprove each candidate against the code, and sorts what survives into a finding (fix now), a deferred observation (for the deep review), a flag (beyond the Project) or a drop, with the reason. `execute` checks each finding again before acting, so a wrong one is answered `rejected` with evidence.
- **Small diffs run fewer lenses.** The lenses and files not covered are listed under "not checked".
- **The ledger stops repeats.** Each round's coordinator and lenses receive the Task's findings with their dispositions, deferred observations and dropped candidates. Anything rebutted or dropped is not raised again without new evidence, and the finding then cites the entry it overturns.
- **The owner's direction has weight, not infallibility.** `validate` never makes an owner-requested change a finding. `execute` does what was asked when that is harmless and reversible, records its objection, and stops with a question when doing it would break something.
- **Pitfalls are learned.** Each lens Skill has a "Known pitfalls" section. The deep review proposes entries where a problem recurred or escaped the light review, and prunes entries that raised nothing true. Where a tool can catch a pitfall, it proposes a check rule instead.

**Designing and planning Steps search through scouts.** A design or plan Step hands its code searches to `scout` subagents, which only read and run on a small model, so that the Step's own stronger model holds what was found and not the search. The scout is Core's own copy (`apps/development/scouts`), but nothing checks which definition runs: a repository or machine with its own `scout` replaces it.

**A reviewing Session takes no instruction or setting from the branch.** A `validate` or `project_review` Session and its lenses run with the project untrusted (`--no-approve`) and load no context file. pi and pi-subagents then ignore the worktree's `.pi/` settings and its agents, save the inputs named below. The Session's `AGENTS.md` is the base branch's, so a rule a pull request adds applies to reviews after it merges.

**The lenses are Core's own copy.** A reviewing Session finds the lens agents in the Development package of the running Core (`PI_SUBAGENT_EXTRA_AGENT_DIRS`), not in its worktree, so it has them in any target repository. An owner who wants them in their own Sessions sets that variable to the package's `apps/development/agents` in their shell, which Core's Sessions do not read.

Before the agent starts, and after the repository's setup, a check (`extensions/check-lenses.mjs`) fails the Step unless pi-subagents would run each lens as the package defines it. It also fails on what pi-subagents reads from the branch whatever the trust: a lens refinement, watchdog settings and scheduled runs (`.pi/subagents/schedules`), which a Session would start when they fall due. A repository's own agent named like a lens is ignored; a machine user's fails every review until it is renamed.

This is not a sandbox. A review does not guard against:

- the code that the setup command and `platform/check` run, with the owner's permissions;
- documents the reviewer reads from the worktree, such as the README;
- a `subagent` call given a `cwd`, which reads a lens refinement there;
- the machine user's own pi settings, including one that has pi-subagents read a file of the branch.

A review Step can ask the owner without waiting for the merge Note:

| | Steer (does not block) | Question (blocks) |
|---|---|---|
| When | The Step can still finish: an owner request that looks wrong, a design open to two readings, a tradeoff the owner may want to choose | The verdict depends on the answer |
| What happens | The outcome carries a flag marked `steer`; the Manager raises a Steer Note and the Task goes on | The Step ends `needs_input` with its question; the Manager raises the question Note |
| The answer returns as | `owner_steer` to the Task's later Steps; from a Project Step's flag, to the Project's next design or plan Step only, and it starts none | `qa` when the Step reruns |

Steer is the default; a question is for when no verdict can be given without the answer.

When a review cannot be completed:

| Case | Behaviour |
|---|---|
| The outcome is invalid (a finding lacks a location, problem, evidence or fix; an item is left unanswered) | The Step fails and its `on_failure` applies |
| A lens subagent fails | The coordinator reruns it once, then lists the lens under "not checked" |
| A lens agent is missing or altered, or the branch holds a lens refinement, watchdog settings, a `.pi/WATCHDOG.md` under an enabled watchdog or scheduled runs | The Session fails before it starts, naming the lens or the file |
| The subagent extension cannot load | The Session fails before it starts; it never reviews silently without lenses |
| `execute` and `validate` still disagree after `validate_max_rounds` | The merge Note shows both sides of each disputed finding |
| The change is too large to read whole | Unread files are listed under "not checked" and a flag suggests a split |
| `platform/check deep` is unavailable | The deep review runs the lenses without it and says so in its report |

Which discipline Skills each Step Skill calls is the Skills' own design. A change to a Skill is a pull request on Development, reviewed like any other change to it (platform architecture §11, §16).

**Visual work.** A Session working on a user interface can run the application in its container and capture screenshots, so its pull request shows behaviour before and after.

## 5. Working documents

Working documents are kept by Development, never in the target repository (specification §4). The Project design and each Task's design and plan are separate documents: markdown, with their visuals as diagrams inside. They are stored in Development's State, one row per version, by Project, Task, kind and version, with the version's state (platform architecture §14).

```mermaid
flowchart LR
    S[Design or plan Step] -->|writes to its Session output| V[New version, staged at the gate]
    V -->|accepted| A[Accepted: fixed]
    V -->|feedback| S
    A -->|read-only| L[Later Steps]
    A --> C[Client: Project and Task pages]
```

- **Written as a Step's result.** A design or plan Step writes its document to its Session's output, outside the workspace. When the Step ends, Development stores them as a new version, staged at the Step's gate. Nothing is committed to a branch.
- **Fixed once accepted.** Passing the gate marks the version accepted, and it is never edited. Feedback produces a new version; earlier versions are kept.
- **Read by later Steps.** A Session gets the accepted versions its Step needs, read-only beside its workspace. A Step revising a document also gets the version under revision and the feedback on it.
- **Read by the owner** on the Project's and each Task's page in the client, rendered, with earlier versions, and in the Review Note at each gate (§7).
- **Shared with the owner's own Sessions** through Core, so an Open Session that settles a design captures it as the new Project's first Project design version (specification §3).
- **Kept after the Project.** When the Project is Done or Abandoned its working documents stay as its read-only record, backed up with the database.

## 6. A pull request's life

Items on a Task's pull request arrive from the GitHub channel through Development's reader (platform architecture §8): review comments, reviews, check results, merges and closes. The Manager sends the Task back to an execute Step with the items to answer — each comment, each failing check, a merge conflict. With the owner's requested changes go the typed feedback, the failing checks and conflicts, and only the comments and reviews of Internal or Trusted originators; the others wait for the comments fork after the next passing validate Step.

A comment that an applied answer leaves unhandled is asked about again: at once after a dismissal, and after the next passing validate Step after an execute.

**Green before the merge gate.** After a passing validate Step the Manager requests the merge only once every check on the pull request has passed, so the owner's merge Note is never about a red pull request. While a check is still running the Task waits, Blocked on the world; a failing check goes back to an execute Step, and to the owner in a Decide Note if it still fails after execute answered it.

**An approval outlives a base that moved.** A pull request is brought up to its base before the owner is asked, and again when the approved merge is applied. If that second rebase changes the branch, the Task waits for its new checks, Blocked on the world, and merges once they pass, without a new execute or validate Step and without asking again; platform architecture §6 (An approval that waits) says what the approval covers. A conflict goes to an execute Step told the files, and a failing check goes back as any other. If GitHub has no check of the commit that rebase replaced, there is nothing to wait for: the owner is told so and asked again at once.

**Red main.** A base branch is red from its first failed check until its latest commit has checks and all of them pass; a cancelled or running check, and a failure inside a cancelled run, change neither. The GitHub reader reads the base branch of every repository with an active Project, before the pull requests, and red or green is recorded per repository and base branch. While it is red, on every Project built on it:

- no execute Step starts, whatever asked for it: the Step stays pending;
- no merge is requested: a Task due to merge is Blocked on the world, "base branch red", which counts as waiting at its merge;
- a failing check or a conflict on a pull request waits, unhandled, while comments and reviews are handled and an open merge Note stays;
- a merge the owner already approved is still carried out once its commit passes every check. If one fails, the Manager gives the approval up, so that the owner is asked again after green. A merge that would be asked for again at once, for want of checks on the rebased commit, waits for green.

Other Steps run. On green the Manager requests the merges that waited, those of Tasks awaiting checks among them, and drops the failing checks that waited, since they were judged against a broken base; the pending execute Steps start by themselves. An open merge Note is the exception, as approving it reads no check of a branch level with its base: if its pull request still fails a check or conflicts, or GitHub cannot say, the merge is withdrawn. The failures then go to an execute Step, or the Task is Blocked on a Decide Note with Retry. The owner's pause of a Project is separate: it still holds its Steps, though not its merge requests. Each change raises one Info Note for the repository: why it paused, at high priority, and what resumed.

**Stacked Tasks.** The next build Task may start while the previous one's pull request waits at its merge (checks running, or the merge Note open), on a branch built on it. Depth is two (`stack_depth`): one Task beneath, one above, so a third waits. Its context names the stacked base, and its pull request targets the branch beneath. A stacked Task's merge is not requested until the Task beneath has merged and its pull request targets the base branch, read from GitHub; until then the Task is Blocked on the world, "awaiting base merge".

The Manager keeps the stack consistent (`manager/stack.py`). When the branch beneath merges, the Task above is rebased onto the base branch and its pull request retargeted, with no Session and an Info Note; a conflict starts an execute Step told the conflicting files (`rebase_conflict`). When the branch beneath gets new commits, from its execute Step or from Core rebasing it to merge, the Task above is rebased onto the new tip. A rebase waits while a Session of the Task above is active or the Manager is being asked about that Task. It is done when the Step ends, or when the answer leads to the merge. A failed rebase changes nothing, a failed retarget asks for no merge, and either blocks the Task on a Decide Note with Retry.

Merging deletes the branch beneath, and GitHub can close a pull request whose base branch is deleted. So Core, before it merges one, moves the open pull requests based on its branch onto its own base, and puts them back if GitHub did not merge it; one it cannot move stops the merge. A pull request that GitHub closed this way after all (the owner merged on GitHub's site, say) is told from one the owner closed by its timeline. The owner's closing abandons the Task; GitHub's blocks it on a Decide Note, whose Retry reopens the pull request before anything is pushed, because GitHub reopens none whose branch was force-pushed while it was closed.

When the Task beneath is abandoned, the Manager asks a `manage` Step about each Task above, which stays Blocked until its Decide Note is answered: rebase onto the base branch without the abandoned work, re-plan (the same rebase, then a plan Step told which Task was abandoned), or abandon. The Manager Step (§3) judges how much the Task above leaned on the abandoned work, and its Decide Note recommends rebase or re-plan, with abandoning the Task as a response of its own.

## 7. Review through Notes

- A gate on a working document raises a Review Note carrying the document itself — its diagrams, images and mockups rendered (platform architecture §12).
- A pull request's merge Note carries its description, its screenshots, the validate Step's report — what was checked and what was found — a link to the accepted Task design it was judged against, and a link to the diff, so the owner reviews the check as well as the change.

A Note body is CommonMark with GitHub tables. Four things in it are drawn; everything else is plain Markdown, and raw HTML outside a mockup block is text, never markup.

| In the body | Written as | The client draws |
|---|---|---|
| Diagram | a fenced block with info string `mermaid` | the rendered diagram |
| Image | `![alt](https://github.com/<repo>/blob/<sha>/<slug>/before\|after/<name>.png?raw=true)` | the image, its alt text if it fails |
| Mockup | a fenced block with info string `html mockup` | the block in a `sandbox` frame (no scripts, no same-origin) |
| Link | `#/tasks/<id>`, `#/projects/<id>` or a full URL | an in-client route or an external link |

Screenshots are stored on the `visual-record` branch, where `publish.sh` puts them, and reach a Note through the pull request's description. An image at any other address becomes its alt text and address, as plain text, and requests nothing. The client decides this on the parsed Markdown (`Markdown.tsx`), for screenshots of the repository that holds Core; `development.manager.note_images.vet_images` also rewrites the common forms in the body itself. A merge Note's order is: summary, description, the validate report, then links to the accepted Task design (with its version) and the diff. A description GitHub would not give shows as unknown; the Note is still raised.

## 8. Evals and the ratchet

Development's verification set holds cases for its checking and planning, grown by the Learnings app from Development's Facts (platform architecture §16) — above all from the owner's corrections at a gate the validate Step had passed. Each of Development's gates ratchets on its own outcomes (platform architecture §9), except `merge_platform_pr`.

## 9. Left to planning

The outcome and flag schemas; how a Session is limited to Development's Skills and how the owner's Sessions find them; container contents for screenshots and where screenshots are kept; the Manager's instructions; the eval fixture format. Decisions already taken below this document's altitude are in [`implementation-decisions.md`](implementation-decisions.md).

## 10. Open questions

- **Invariant 2's reach** bears on the owner reviewing a Project's implementation as a whole; see platform architecture §23.
