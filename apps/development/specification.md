# Development specification

The concepts of the Development app, *what its work is and how that work should be done*, extending the [platform specification](../../docs/specification.md) and using its vocabulary. How the app is built is in its [README](README.md).

Nothing here is permanent: question anything it says and propose something better.

## Subject

Changes to the owner's software repositories: designing them, planning them, building them, verifying them and offering them for merge. Not deployment, and nothing outside a repository.

The same way of working applies whoever does it: Development's agents in Unattended Sessions, or the owner with an agent in an Attended or Open Session.

## The governing idea

The platform's scarce resource is the owner's attention and ability to verify work they did not produce ([the governing idea](../../docs/specification.md#the-governing-idea)). For Development that means:

- work is shaped so that each review is small, visual and at the right altitude;
- the Manager, not the owner, carries the review of detail, once it has earned it;
- the owner's review recedes over time, gate by gate, until the owner reviews only a Project's design before work starts and its finished implementation once every Task is done.

## Layers of work

A Project moves through layers, each at its own altitude. Each layer's result is held at its gate before the next begins.

```mermaid
flowchart TD
    PD["Project design"] -->|gate| PP["Project plan"]
    PP -->|gate| TD
    subgraph T[Each Task, in order]
      TD["Task design"] -->|gate| TP["Task plan"]
      TP -->|gate| EX["Execute"]
      EX --> VA["Validate"]
      VA -->|findings| EX
      VA -->|gate: merge| M(( ))
    end
    M --> PV["Project review"]
    PV -->|gate| D(("Done"))
    PV -->|recommendations| PP
```

A Done Project still takes the owner's edits to its title and goal and Notes raised on it. A Note starts a Project plan Step that proposes Tasks or no change, and a new Task reopens the Project, which then ends through the Project review again.

| Layer | Kind of Step | Answers | Altitude |
|---|---|---|---|
| **Project design** | Planning, on the Project | What the Project is for and must do — behaviour, goals, non-goals, anti-goals, constraints — and the architecture, main interfaces and key design changes that meet it, with the approaches considered | High: no Task breakdown, no implementation detail |
| **Project plan** | Planning, on the Project | The Tasks, in order, each deliverable as one reviewable change | One line of intent per Task, and its why |
| **Task design** | Planning, on the Task | How the Task is built, with the reasoning | Detailed enough to plan from |
| **Task plan** | Planning, on the Task | The implementation steps in order, and how each is tested | Detailed enough to build from; not the code itself |
| **Execute** | Carrying out | The code and tests, as a proposed change to the codebase | — |
| **Validate** | Checking | Whether the change meets its Task design, or justifies departing from it, and meets the standards ([Standards and Skills](#standards-and-skills)) | — |
| **Project review** | Checking, on the Project | Whether the whole implementation meets the Project design, and the repository's long-lived documents describe it; what it would change, as recommendations | — |

A planning Step on a Task may ask for a **spike**: a Step that answers one question about behaviour, which reading cannot, with evidence, and keeps nothing it changed. The asking Step reruns with the result. A spike runs only on request and is not a layer.

A Project begins either from the owner's request, with the Project design drafted for the owner to shape, or from a design the owner has already settled in an Open Session and captured as a new Project ([Open Sessions](../../docs/specification.md#open-sessions)). Either way the Project design passes its gate before the Project plan.

Every design records its real choices: the options considered, the one chosen, and why. A choice with one obvious answer is not recorded.

**Nothing is set in stone.** A later layer may overturn an earlier decision, existing code or existing tests when the trade-off favours it, and says so ([Judgement](#judgement)).

## Working documents

The Project design and each Task's design and plan are **working documents**. They are never part of a change to a repository: Development keeps them itself, and the owner reads them in the platform. A repository holds only what is meant to last.

Each version a gate accepts is fixed. Feedback produces a new version beside it, and later layers build and check against the accepted one. A design is not rewritten to match what was built. Where a change departs from its Task design, the change itself states each departure and why, so the accepted design and the change can always be compared.

What must last — what the code cannot say — reaches code, tests and long-lived documents in the change that makes it true, never afterwards. When the Project ends, its working documents stay with it as its read-only record.

## Review

**The Manager owns quality.** It delegates checking to the validate Steps, decides what their findings lead to, and decides what reaches the owner.

| | The owner reviews | The Manager carries |
|---|---|---|
| **At the floor** | The Project design and plan, every Task design and plan, and every change — its code, its behaviour and its visuals | A first check of every change, its must-fix findings resolved before the owner looks |
| **The goal** | The Project design, and the Project's implementation once all Tasks are done | All Task-level design and code review |

The way from one to the other is the ratchet, gate by gate ([Policy](../../docs/specification.md#policy)). Development's gates start at the autonomy floor, as every app's do ([App lifecycle](../../docs/specification.md#app-lifecycle)). When the owner corrects a change that the validate Step passed, that correction is the signal the ratchet and the learning loop need: it becomes an eval case, and the verification set of Development's checking grows from it ([Principle 1](../../docs/specification.md#principles), [Invariant 3](../../docs/specification.md#invariants)).

**The Project review** is the one review of a finished Project. It reads everything the Project changed with every lens and the deep checks, and checks the result against the Project design and the long-lived documents. It only reports: it changes no file and opens no pull request. Its report is observations, recommendations (a proposed pitfall entry is one) and a verdict on the design. The owner approves it. Each recommendation becomes a Task through the Project plan, with its own design and plan, and the review runs again when they are done. When the review recommends nothing and passes, the Project is complete. After two rounds with recommendations outstanding the owner decides: another round, or accept the Project as it is.

## Judgement

An agent in a Step decides within its scope, flags what lies beyond it and carries on, and stops only when it cannot finish without an answer. The `judgement` Skill holds how.

- **The Manager decides** what each flag and stop becomes. No flag asks the owner to decide anything, save a Steer flag, which puts a question only the owner can answer.
- **The Project decides what is in scope.** A finding is the Project's work when an outcome of its design fails without it. Anything else goes to the repository's roadmap. The owner is told, and asked nothing; only what no Task has written by the Project review takes a Task to record.
- **Asked once.** Where the Manager changes a Project's design or plan, it has the change drafted, and the owner is asked only to approve it.
- Harm happening now, such as an exposed secret or lost data, is told to the owner at once.
- A Project is not reviewed while a Steer flag or a drafted change awaits the owner.

## Standards and Skills

Development's way of working is held in [Skills](skills/) ([Capabilities](../../docs/specification.md#capabilities)): versioned procedures that can be wrong and are verified like any other work.

- **Step Skills**, one per layer of work, each carrying its layer's procedure.
- **Discipline Skills**, each one way of working used across layers. A Step Skill calls the ones it needs rather than repeating them, so each way of working is written once.

The standards are discipline Skills: [`visual-design`](skills/visual-design/SKILL.md) (designs and change descriptions explain through visuals first), [`document-standards`](skills/document-standards/SKILL.md) (documents, comments and agent files) and [`code-standards`](skills/code-standards/SKILL.md) (code, tests and the pull request that delivers a change).

The same Skills serve every Session that does Development's work, attended or not. Where a Skill needs a decision beyond its Step, it goes to the Manager, whether the Manager is the owner or an agent.
