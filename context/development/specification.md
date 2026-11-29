# Development Specification

> **Scope.** The concepts of the Development app — *what its work is and how that work should be done* — extending the platform [`specification.md`](../specification.md). It uses the platform's vocabulary and does not redefine it. It says nothing about how the app is built; that is [`architecture.md`](architecture.md).
>
> **Nothing here is permanent.** A later session is welcome to question anything it says and to propose something better.

---

## 1. Subject

Changes to the owner's software repositories: designing them, planning them, building them, verifying them and offering them for merge. Not deployment, and nothing outside a repository.

The same way of working applies whoever does it: Development's agents in Unattended Sessions, or the owner with an agent in an Attended or Open Session.

## 2. The governing idea

The platform's scarce resource is the owner's attention and ability to verify work they did not produce (platform §2). For Development that means:

- work is shaped so that each review is small, visual and at the right altitude;
- the Manager, not the owner, carries the review of detail, once it has earned it;
- the owner's review recedes over time, gate by gate, until the owner reviews only a Project's design before work starts and its finished implementation once every Task is done.

## 3. Layers of work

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
    M --> PV["Project validate"]
    PV -->|gate| CL["Cleanup Task"]
```

| Layer | Kind of Step | Answers | Altitude |
|---|---|---|---|
| **Project design** | Planning, on the Project | What the Project is for and must do — behaviour, goals, non-goals, anti-goals, constraints — and the architecture, main interfaces and key design changes that meet it, with the approaches considered | High: no Task breakdown, no implementation detail |
| **Project plan** | Planning, on the Project | The Tasks, in order, each deliverable as one reviewable change | One line of intent per Task, and its why |
| **Task design** | Planning, on the Task | How the Task is built, with the reasoning | Detailed enough to plan from |
| **Task plan** | Planning, on the Task | The implementation steps in order, and how each is tested | Detailed enough to build from; not the code itself |
| **Execute** | Carrying out | The code and tests, as a proposed change to the codebase | — |
| **Validate** | Checking | Whether the change meets its Task design, or justifies departing from it, and meets the standards (§7) | — |
| **Project validate** | Checking, on the Project | Whether the whole implementation meets the Project design | — |
| **Cleanup** | The Project's closing Task | What must last moved into code and long-lived documents; the working documents removed | — |

A Project begins either from the owner's request, with the Project design drafted for the owner to shape, or from a design the owner has already settled in an Open Session and captured as a new Project (platform §8). Either way the Project design passes its gate before the Project plan.

Every design records its real choices: the options considered, the one chosen, and why. A choice with one obvious answer is not recorded.

**Nothing is set in stone.** A later layer may overturn an earlier decision, existing code or existing tests when the trade-off favours it, and says so (§6).

## 4. Working documents

The Project design and each Task's design and plan are **working documents**. They exist while the Project runs and are removed by the Cleanup Task, once what must last has moved into code, tests and long-lived documents.

A design is not rewritten to match what was built. Where a change departs from its Task design, the change itself states each departure and why.

## 5. Review

**The Manager owns quality.** It delegates checking to the validate Steps, decides what their findings lead to, and decides what reaches the owner.

| | The owner reviews | The Manager carries |
|---|---|---|
| **At the floor** | The Project design and plan, every Task design and plan, and every change — its code, its behaviour and its visuals | A first check of every change, its must-fix findings resolved before the owner looks |
| **The goal** | The Project design, and the Project's implementation once all Tasks are done | All Task-level design and code review |

The way from one to the other is the ratchet, gate by gate (platform §5). Development's gates start at the autonomy floor, as every app's do (platform §6). When the owner corrects a change that the validate Step passed, that correction is the signal the ratchet and the learning loop need: it becomes an eval case, and the verification set of Development's checking grows from it (platform Principle 1, Invariant 3).

## 6. Judgement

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

- **Within scope, the agent decides.** Departing from the Task design is allowed when the trade-off favours it.
- **Outside scope, the agent flags and carries on.** A **flag** is a finding beyond the Step's scope, reported with its outcome: what was found, why it matters, and what it suggests — a new Task, a revisit of the Project design, or something the owner should know. If the Task is a rename, every use is aligned within it; if the agent merely notices a concept named two ways, it flags it.
- **The agent stops** only when it cannot finish without an answer, and says exactly what it needs. Agents do not escalate; Managers do (platform §7).
- **The Manager decides** what each flag and stop becomes. Absorption is deferred (platform §7), so for now every flag reaches the owner as a Note.
- A Project is not validated while any of its flags is unanswered.

## 7. Standards

### Visual first

Designs and change descriptions explain through visuals wherever a visual is clearer than prose: diagrams for structure, flow, state and sequence; mockups for anything the owner will see; short code excerpts only for key interfaces. A change whose behaviour is visible shows it before and after. Prose carries the reasoning the visuals cannot.

### Documents and comments

- **Few documents.** A repository's specification and architecture, where it needs them, explain what code cannot. Everything else is code with plain docstrings.
- **Altitude.** Long-lived documents are high level: concepts, architecture, how to build and check. Implementation detail lives in the code.
- **Tense.** Documents and comments describe the current state or the target state, never a change between states.
- **One home per fact**, referenced from elsewhere.
- **Brevity.** A comment or docstring says what its element is, or why it is unusual. It does not explain how the element fits the larger picture; the code and the long-lived documents make that clear.
- **Agent files are light.** A repository's `AGENTS.md` routes to its README, which says how to build and check it, and to its long-lived documents. Ways of working live in Skills.

### Code

- **Plain and readable.** A clever construction only where nothing simpler will do, with a line saying why.
- **Single responsibility, at every level.** Components, modules, classes and functions each do one thing.
- **Fail loudly, where it goes wrong.** Outside input is validated where it enters, and trusted after. No look-before-you-leap checks scattered through the code, and no fallbacks or defaults for missing or malformed input.
- **One name per concept.** Each concept has one name and one meaning everywhere — code, tests, documents, interface. A repository's specification, where it has one, is the source of its names. A rename is never avoided because of how far it reaches.
- **Absent only where it can be.** An optional value is used only where something can genuinely be absent — not as a placeholder, a default or a signal.
- **Tests specify behaviour.** Written first, they test what the code does, not how. A test that pins old behaviour changes with the behaviour.
- **Tools first.** Linters, formatter, type checker and tests pass before work is handed on. Whatever a tool can enforce is enforced by the tool; these standards cover what tools cannot.

### Changes

A change is delivered as one pull request per Task. Its description is visual first, states any departures from the Task design and why, and stays current as the change evolves. Every review comment and failing check on it is either addressed or answered with a reason.

## 8. Skills

Development's way of working is held in Skills (platform §9): versioned procedures that can be wrong and are verified like any other work.

- **Step Skills**, one per layer of work, each carrying its layer's procedure.
- **Discipline Skills**, each one way of working used across layers — writing a design visually, writing a plan, test-driven development, debugging, verification, giving and receiving review, the standards of §7, judgement, and managing a pull request through its life.

A Step Skill calls the discipline Skills it needs rather than repeating them; each way of working is written once. The same Skills serve every Session that does Development's work, attended or not. Where a Skill needs a decision beyond its Step, it goes to the Manager — whether the Manager is the owner or an agent.
