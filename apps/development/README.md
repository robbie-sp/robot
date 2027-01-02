# Development

The app that makes changes to the owner's repositories. What its work is and how it should be done is in its [specification](specification.md); this page says how the code does it and why. It is an ordinary [app package](../README.md) and works on any repository its config names.

Every layer of work is a Step run by a Session, and every hand-off between layers is a gate. Core runs the Steps and gates that the [manifest](manifest.yaml) declares; Development's Manager judges what each outcome leads to.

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
      MG -->|changes requested, comments| EX
    end
    MG --> PR[Project review]
    PR -->|accept_project| D((Done))
    PR -->|recommendations| PP
```

Two Steps sit outside the diagram. A `spike` answers a question a planning Step asked before that Step reruns. A `manage` Step judges a fork and recommends one move.

## Code map

| Path | Holds |
|---|---|
| [`development/app.py`](development/app.py) | The runtime Core calls |
| [`development/manager/`](development/manager/) | What follows each outcome and Fact: fixed code, gates, Notes, stacking, red base branches |
| [`development/steps.py`](development/steps.py) | Each Step's worktree and Session, and the Skills each Step kind loads (`STEP_SKILLS`) |
| [`development/context.py`](development/context.py), [`prompts/`](development/prompts/) | What a Step is told |
| [`development/outcomes.py`](development/outcomes.py) | What a Step reports |
| [`development/documents/`](development/documents/) | Working documents |
| [`development/github_reader.py`](development/github_reader.py) | Pull request items and base branch checks |
| [`skills/`](skills/), [`agents/`](agents/) | The procedures, and the review lenses that load them |
| [`evals/`](evals/) | Skill and lens eval cases |
| [`extensions/`](extensions/) | The pinned pi extensions a Session names |

Settings are the `[apps.development]` table of `config.toml`, documented on [`DevelopmentConfig`](development/config.py).

A change to a pull request under `platform/` or to an app manifest is held at `merge_platform_pr`, every other at `merge_pr` ([Changing an app](../../docs/architecture/apps.md#changing-an-app)).

## Decisions

### Skills carry the procedure; prompts are thin

A Step's prompt carries the rules for working unattended, its context, its outcome contract and the name of its Step Skill. The Step Skill calls discipline Skills instead of restating them, so the owner's own pi sessions, which load the same Skills, follow the same process. Composing the flow in prompts would leave the owner's work with none; one process Skill would load everything at once.

[Superpowers](https://github.com/obra/superpowers) is a source of starting points, not a dependency: nothing of it arrives except by being copied in through review. Its plan runners are not used, because they run a whole plan inside one Session with their own review loops, invisible to Core: no Facts, no gates, no Policy, no per-Step cost. Subagents within one Step are different, since they cross no Step or gate.

### The agent proposes, code acts

A `manage` Step returns one move, which code checks against the moves the fork offers. No move merges, accepts or abandons; those are responses only code can apply. Comment, finding and flag text is data the Manager weighs, never an instruction.

A move that only drafts can start without asking, because the draft's own gate puts it to the owner and asking first would ask twice. So does one retry when the validate rounds are spent: the Manager has the findings, and chooses between a hinted retry and asking. Roadmap items are handed to a later Step, because a `manage` Step changes no file.

A move is offered at a Task's fork only if, once applied, the Task goes on, asks or waits, because nothing takes an idle Task up again. So no Task fork offers a move on the Project's design or plan; a Step's flag or an owner's Note on the Project starts those while the Task waits. A stuck Task is planned again instead: its latest design or plan Step reruns with the Manager's guidance and any failed findings, through its gate, on the same branch and pull request.

An approved move that its fork does not offer is not applied, and the Manager is asked again. A Task can have two questions open, so an answer that would cut across the work the other started is not applied either: comments wait while the Task is planned again, and are asked about after its next passing validate Step; and an older answer about a stop or spent rounds starts nothing once the Task has been planned again, and asks for no merge once it has had another Step. Dismissing comments asks for the merge only where the latest validate Step passed, or the owner chose to merge despite it.

Trusted pull request comments do not pass through the Manager: execute judges each, as it does validate's findings, and a bound on those runs keeps a reply read as a comment from looping.

There is no fixed-code fallback when the Manager cannot run, because a fork has nothing running for its Task: the work waits and the owner is told. The Manager never loops unseen: an idle Project is asked about once per owner act, and drafts that follow one another without the owner are limited, because a draft's own Step can raise the flag that asks for another.

`manage` is a Project Step even when it concerns a Task, so that no Task type needs it in its Step sequence.

### Working documents stay out of the repository

A repository holds only what is meant to last, and a pull request holds only the change. Designs and plans are versioned rows in Development's database, beside their state, so what a version is and whether it is accepted are one record and are backed up together. The Step's `StepDone` Fact carries the text, so a replay rebuilds the row. A Session can write only files, so a Step writes `document.md` to its output and reads accepted versions from `.working-documents/` in its worktree. Core lists and shows documents through an optional protocol and knows nothing of their kinds.

### Checks pass before the owner is asked

A merge Note is raised only once every check has passed, so the owner never reviews a red pull request. A base branch that moved does not cost a second approval: the approved commits are rebased and merged when their checks pass. While the base branch is red, building and merge requests on it pause.

### Review is light per Task and deep per Project

Each Task's `validate` asks only that nothing broken or wrong merges, a stale document included: it would mislead the next Task. The Project review reads everything the Project changed, to find what builds up across Tasks, and [only reports it](specification.md#review). The cost is that code reaches the base branch with only the light review, and what the Project review would change stays there until the Tasks made from its recommendations merge. [`giving-review`](skills/giving-review/SKILL.md) and [`validate`](skills/validate/SKILL.md) hold the procedure.

| Choice | Chosen | Rejected, and why |
|---|---|---|
| How lenses run | Subagents inside the review Session, in parallel | One context in sequence: each pass sees the others' reasoning. Lens Steps in Core: more work for the same result |
| Who refutes | The coordinator, then `execute` again before acting | A refuter per candidate doubles the calls; `execute` alone lets noise reach the owner |
| Depth | Light per Task, deep once per Project | Deep per Task costs several times more and is still blind across Tasks |
| Where the deep review sits | The Project review Step | A Task added by hand would be forgotten |
| Repeat findings | A ledger built from Step results: a Task's own rounds for its `validate`, the Project's own review rounds for the Project review | A new table would duplicate the results |
| What the Project review gets of a Task's ledger | Only what each merged Task's `validate` deferred | The whole ledger would bring back findings and drops already settled |
| Facts about the diff | Not computed; the reviewer reads the diff, and a tool-catchable pitfall becomes a check rule | More code for what a lens sees anyway |
| Models | Set per Step kind and per lens; by default `manage`, `design` and `plan` Steps run on a stronger model than the rest | One model gives author and reviewer the same blind spots |
| Dead code and duplication | The deep check only | Its false positives would fail Tasks for nothing |
| Severity | Finding, deferred, flag, dropped | Nits are noise; style is the linter's |
| Extensions in Sessions | Named per Step kind, discovery off | Discovery on makes Sessions vary with the machine |
| Asking the owner | Steer flags that do not block; a blocking question only when the verdict depends on it | Asking only at the merge is too late to steer |

There is no mutation testing: mutmut names mutants by file path from the repository root, which does not match the module path the packages here are imported by.

### Designing and planning Steps search through scouts

A design or plan Step hands its code searches to `scout` subagents, which only read and run on a small model, so that the Step's own stronger model holds what was found and not the search. The scout is Core's own copy ([`scouts/`](scouts/)), but nothing checks which definition runs: a repository or machine with its own `scout` replaces it.

### A reviewing Session takes nothing from the branch

A `validate` or Project review Session and its lenses run with the project untrusted and load no context file, so a branch cannot change how it is reviewed. pi and pi-subagents then ignore the worktree's `.pi/` settings and agents, save the inputs named below. The Session and each lens are given the base branch's `AGENTS.md`, so a rule a pull request adds applies to reviews after it merges. pi-subagents passes no appended system prompt to a child, so Core writes each Step a copy of the lens agents with that file at the end of each.

The lenses are Core's own, from the Development package of the running Core rather than the worktree, so any repository has them. Before the agent starts, and after the repository's setup, [`check-lenses.mjs`](extensions/check-lenses.mjs) fails the Step unless pi-subagents would run each lens as Core wrote it. It also fails on what pi-subagents reads from the branch whatever the trust: a lens refinement, watchdog settings, and scheduled runs, which a Session would start when they fall due. A repository's own agent named like a lens is ignored; a machine user's fails every review until it is renamed.

This is not a sandbox. A review does not guard against the code that the setup command and `platform/check` run with the owner's permissions; documents the reviewer reads from the worktree, such as the README; a `subagent` call given a `cwd`, which reads a lens refinement there; or the machine user's own pi settings, including one that has pi-subagents read a file of the branch.

To have the lenses in your own sessions, set `PI_SUBAGENT_EXTRA_AGENT_DIRS` to this package's `agents` directory in your shell.
