# Development Implementation Decisions

> **Scope.** Decisions already taken about how the Development app and its Skills are built, and how this repository adopts the process, below the altitude of [`architecture.md`](architecture.md). Planning starts from them rather than reopening them. Each entry is removed once the code, Skill or document it shapes carries it.
>
> **Nothing here is permanent.** A later session is welcome to challenge any decision with a better one.

---

## 1. How the Skills are organised

**Step Skills built from discipline Skills; prompts are thin.** Each Step's prompt carries only the rules for working unattended, the Step's context, its outcome contract and the name of its Step Skill. The procedure is in the Step Skill, which calls discipline Skills rather than restating them.

Considered and not chosen:

| Option | Why not |
|---|---|
| Discipline Skills composed by each Step's prompt | The flow lives in app prompts, so the owner's own work would have none |
| One process Skill plus a standards document | One large document loaded whole; nothing reusable; Skills could not call one another |

## 2. Superpowers and yolo as starting points

[Superpowers](https://github.com/obra/superpowers) is not a dependency and is not loaded. The parts worth keeping are copied into Development's Skills as starting points and rewritten to the specification; nothing upstream reaches Development except by being copied in through review.

| Superpowers skill | Becomes |
|---|---|
| test-driven-development, systematic-debugging, verification-before-completion | Discipline Skills, trimmed |
| requesting-code-review | Giving review: the `validate` Step Skill's core |
| receiving-code-review | Receiving review: how `execute` answers findings, comments and checks |
| writing-plans | Writing plans: bite-sized steps, each with how it is tested, but no full code in every step |
| brainstorming | The basis of `project-design`: visual first, writing the Project design as a working document (architecture §5), its questions going to the Manager |
| writing-skills | Writing Skills, for maintaining Development's own |

`writing-skills` was restored with its testing method: baseline first, micro-tests against a control, and pressure scenarios for rule-based Skills, as set out in `skill-writing`.

Not used:

| Superpowers skill | Why |
|---|---|
| using-superpowers | Its rule of asking a person before anything conflicts with Sessions where nobody is present |
| using-git-worktrees, finishing-a-development-branch | Core and Development own workspaces, pull requests and merges |
| executing-plans, subagent-driven-development, dispatching-parallel-agents | They run a whole plan inside one Session with their own review loops, invisible to Core: no Facts, no gates, no Policy, no per-Step cost. Core runs the Steps (platform architecture §10). Subagents within one Step are a different case and are allowed: a review Step's lens subagents cross no Step or gate, its outcome is still one Fact, and their cost is the Session's ([Agentic review design §6](../../docs/projects/agentic-review/design.md)) |
| diagnosing-superpowers | Only about superpowers itself |

The yolo project's git skills (`git-create-pr`, `git-address-pr-issues`, `git-monitor-pr`, `git-babysit`, `git-commit`, `git-push`, `git-ship`) are starting points for pull-request management in the same way.

## 3. The owner's own Sessions

Until the platform's Attended and Open Sessions exist, the owner works on this repository in pi directly. Those sessions load the same Development Skills from `apps/development/`, so the owner and Development follow one process now, not only once the platform client is built.

## 4. Visual record for user interfaces

A change to a user interface is covered by end-to-end tests whose recorded steps and traces show the behaviour, in the manner of the yolo project's Playwright suite. The before-and-after screenshots in a pull request come from them.

## 5. This repository adopts the process

- **`AGENTS.md` replaces `CLAUDE.md`**, kept light: what the repository is, routing to the README and to `context/`.
- **A README at the root** says how to build and check the repository.
- **`docs/superpowers/` is removed.** The desktop UI design notes it holds move first, beside the prototype in `design/` or into platform architecture §13, and §13's link follows them.

## 6. Working documents

- **Identity.** A document is identified by Project, optional Task, `kind` and an integer `version` from 1 within that key. The kinds are `project_design` (Project-level) and `task_plan` (Task-level); a Task's design and plan are one `task_plan` document: the Task design Step writes its first four sections (v1, accepted at `accept_task_design`) and the Task plan Step adds the Execution plan as a later version. A version is one markdown text; visuals are diagrams inside it.
- **Storage.** The document text is a column of the version's row in Development's database, next to its version and state, so what a version is and whether it is accepted are one record, backed up with the database. A plan Step still writes `document.md` to its Session's output, because a Session can write only files; `parse_outcome` reads it into the outcome, so the `StepDone` Fact carries the text and replay rebuilds the row. A document with no Step (imported, or captured from the owner) carries its text in `DocumentStored`, with its `state`: `accepted` for an imported design of a Project that predates the gate, `staged` for a design captured from the owner, which the Project's design Step then checks and supersedes. Nothing is rewritten, which keeps an accepted version fixed. Images and other files beside a document are not kept.
- **Index.** Development's `dev_documents` table (project, Task, kind, version, state, step, body), projected from Facts: a done design or plan Step stages a version (a Project's design Step stages `project_design`), its gate accepts it, and `DocumentStored` (declared by Development) creates a version in the state it names for the two documents with no Step. States are `staged`, `accepted` and `superseded`.
- **Core stays ignorant of documents.** Core's client API lists and reads them through an optional app protocol (`DocumentSource`); an app without it answers 404.
- **Steps read them from the worktree.** Context assembly copies the accepted versions a Step needs, read-only, into `.working-documents/` of its worktree, which is excluded from git. A Step writing a document, a Task's design or plan or a Project's design, gets `$ROBOT_DOCUMENT_DIR` beside its outcome file. A Project's design Step is handed the staged `project_design` if there is one, else the accepted one.
- **The owner's pi sessions use Core's client API on localhost**, not the broker, which is scoped to one Step's Session. They read with `GET /api/projects/<id>/documents` and propose a design by posting an owner Note whose `subject` carries `"document": "project_design"`. The `working-documents` Skill gives the commands.

## 7. The Agent Manager

- **One `manage` Step kind, always a Project Step.** The Task it is about is in its input (`scope_task_id`), not its `task_id`: a Task Step kind would need an entry in each Task type's `steps` and a branch in the sequencing, for a Step that sequences nothing. Its scope sets the context and the moves offered.
- **Development calls the Manager itself** (`Manager.ask`) at each fork, until Core's Triggers can start Project Steps. The input holds the fork, the scope and the Fact that raised it; one Step starts per scope and Fact, and comments in one batch share one.
- **The agent proposes, code acts.** The outcome carries one `Move`; code checks it and raises the Decide Note; the owner's answer applies it. The set of actions names no merge, accept or abandon.
- **Alternatives are text.** Choosing one, or "Something else", sends the owner's words back to the Manager in a new Step. Code cannot apply free text.
- **No fixed-code fallback, no hold.** A failed Manager raises one Note; "run it again" starts a Step that reads the situation then.
- **The idle ask is bounded by the owner.** The pump runs after every Fact, the Manager's own included, so a Project is asked about when no `manage` Step of it has started since the owner's last act and no Decide Note of the Manager awaits an answer.
- **A Note raised before the change still works.** Flag, Steer and beneath-abandoned answers keep their branches.
