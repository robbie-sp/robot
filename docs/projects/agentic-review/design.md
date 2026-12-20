# Agentic review: design

> **Layer.** The Project design (Development specification §3), settled in an attended session from the research in [`docs/research/agentic-code-review.md`](../../research/agentic-code-review.md). It is built outside Development, in Claude Code, as the stack of pull requests in [`plan.md`](plan.md), which takes the place of the Project and Task plan Steps. When Development keeps working documents itself (Development roadmap Task 3), this file is imported as the Project's accepted Project design.

## 1. Goal

Make Development's review of its own changes trustworthy enough that the owner can stop re-reviewing them, at a cost that fits a personal platform.

The owner is the only human reviewer, and no agent reviews pull requests in CI. **Development's review is therefore the only machine review a change gets** before the owner sees it at the merge gate. The ratchet lets the owner's review recede only where that review has earned it (Development specification §5). Earning it needs a review that:

- finds real problems;
- raises little that isn't one;
- does not raise the same thing twice;
- learns from what it missed;
- says what it checked and what it did not;
- leaves a record from which its accuracy can be measured.

The research's main lessons shape the design:

- **Precision through evidence and refutation.** A finding the reviewer cannot show from the code is not reported.
- **Focused lenses.** Each lens looks for one kind of problem, so it stays sharp and quiet.
- **Layers.** Deterministic tools take what they can; the agent takes what they cannot.
- **Measure.** Each finding's fate is recorded.

The owner's further steer adds one more: **spend review where it pays.** A light review per Task catches what must not merge. A deep review and refactor at the end of each Project catches what only shows across Tasks: duplication, drift, slop.

## 2. Today's validate, and what changes

```mermaid
flowchart LR
  subgraph Today
    E1[Execute<br/>build, check, push,<br/>open PR] --> V1[Validate<br/>one Session, one read,<br/>procedure in the prompt]
    V1 -->|"fail: findings (strings)"| E1
    V1 -->|pass| N1[Merge Note]
    E1 -.-> C1[Cleanup Task<br/>removes design.md]
  end
```

```mermaid
flowchart LR
  subgraph After
    E2[Execute<br/>build, check, self-review,<br/>push, draft PR] --> V2[Validate: light<br/>coordinator + lens subagents,<br/>refute, ledger]
    V2 -->|fail: findings with evidence| E2
    V2 -->|pass: PR marked ready| N2[Merge Note<br/>with report]
    N2 -.->|all Tasks merged| R[Closing Task<br/>Review: deep → execute: refactor → validate: light]
  end
```

| Part | Today | After |
|---|---|---|
| Step sequence, `validate_max_rounds` (2), Manager reactions | As in `manager/tasks.py` | **Same** for build Tasks |
| Where the procedure lives | Mostly in `prompts/validate.md`, partly duplicated in `giving-review`; no Skills loaded (`STEP_SKILLS` empty) | In Skills only. Prompts name the Skills (this is Development roadmap Task 11's work for validate and execute). |
| How the change is read | One pass by one agent | A coordinator dispatches **lens subagents**, refutes their candidates, and owns the verdict |
| Findings | `list[str]` | Structured: location, problem, evidence, fix |
| Repeat findings across rounds | Nothing prevents them | A per-Task **review ledger** of findings, rebuttals and dropped candidates is given to every round |
| Owner's direction | "Owner wins", and validate must pass a change it disagrees with | **Same weight**, and validate may now say it disagrees, in a Steer Note |
| Asking the owner mid-Task | Only by stopping with `needs_input` | **Steer Notes** raised at once without stopping the Task. A blocking question still stops the Step. |
| What the owner sees | Summary and findings | Plus what was run and read, what was not checked, the risk, and every finding's fate |
| The PR before validation | Open, not draft | Draft until validate passes |
| Closing Task | `cleanup`: deletes `docs/projects/<slug>/` | **Project review:** a deep review of everything the Project changed, a refactor, a light validate, and (until roadmap Task 3) the design-file removal |
| Models | One for every Session (`pi_model`) | Chosen per Step kind and per lens |
| Extensions | None (`--no-extensions` for every Session) | Named per Step kind, like Skills. Review Steps name the subagent extension. |
| Deterministic layer | ruff (all rules), pyrefly, pytest, one hand-written boundary test | Plus import-linter in the check. Duplication, dead code and mutation testing run in a deep-check entry used by the Project review. |

## 3. What must be true when done

1. Validate and execute Sessions load their Skills by name, and their prompts carry no procedure.
2. Validate runs as a coordinator with lens subagents. It reviews in lenses that each live in exactly one Skill.
3. The coordinator attempts to refute every candidate against the code, and reports only what survives. Every finding carries a location, the problem, the evidence and the fix.
4. A Task's review ledger keeps every finding with its disposition, and every dropped candidate with its reason. Each round receives the ledger and does not raise again what it records as rebutted or dropped, unless it brings new evidence.
5. Execute reviews its own diff with the light lenses before pushing. It answers every finding with a disposition and evidence, as data in its outcome.
6. Execute opens the PR as a draft. It is marked ready only when validate passes.
7. Every Project ends with a Project review Task:
   - a deep review over all files the Project changed, with every lens and the deep checks;
   - a refactor execute;
   - a light validate.
8. Lenses carry known pitfalls, and the Project review proposes new ones from the Project's ledger and the owner's corrections.
9. The model for validate, for the Project review, and for each lens is configurable.
10. `platform/check` enforces import boundaries with import-linter. `platform/check deep` runs duplication, dead-code and mutation checks on given paths.
11. The merge Note shows the verdict, what was run and read, what was not checked, the risk, and every finding across rounds with its disposition.
12. The share of findings fixed, rebutted and later contradicted by the owner can be computed from recorded Facts.
13. Validate eval cases exist, in the `evals/<case>/case.yaml` form:
    - a planted slop pattern;
    - a weakened test;
    - an architecture boundary breach;
    - false-positive bait;
    - a repeat of a rebutted finding.
14. A review Step can raise a Steer Note that reaches the owner at once without stopping the Task. The answer reaches the Task's next Step as guidance.

## 4. Non-goals, anti-goals, constraints

**Non-goals:**
- An agent reviewer on GitHub or in CI. The owner reviews PRs, and validate is the machine review.
- Several review sources. The owner is the only PR commenter, so every PR comment is the owner's.
- Proposing eval cases and pitfalls automatically from Facts. That is the Learnings app, in the Knowledge, Evals, Ratchet and Learnings roadmap project; this Project leaves the record it needs.
- Drawing the merge Note richly (Development roadmap Task 8 and the Client UI briefs).

**Anti-goals:**
- A reviewer that comments a lot. Fewer, surer findings win.
- Style findings, which belong to the linter.
- Confidence scores in place of evidence.
- The same finding argued round after round.
- Quality polishing at Task level that the Project review would do better with the whole Project in view.

**Constraints:**
- **Validate is read-only.** It never commits, pushes or comments.
- **One home per procedure.**
  - *How to review* (light or deep, independent or self-review): `giving-review`.
  - *How to answer review*: `receiving-review`.
  - *What each lens looks for*: that lens's Skill, used both when writing and when reviewing.
- **Core runs the Steps.** Subagents live only *inside* one Step's Session. They never carry work across Steps, gates or Tasks (§6 revisits implementation decisions §2 on this).
- **Pinned merges.** Core changes (the Session profile and `SessionSpec`) merge through `merge_platform_pr` (Invariant 2).
- **Any repository.** Lenses and the procedure are general. Repository-specific knowledge comes from the repository's own long-lived documents, and later from Knowledge.

## 5. The design

### 5.1 Two tiers of review across a Project

```mermaid
flowchart LR
  subgraph T1[Task 1]
    a1[execute] --> b1[validate: light] --> m1((merge))
  end
  subgraph T2[Task 2]
    a2[execute] --> b2[validate: light] --> m2((merge))
  end
  subgraph TN[Task n]
    an[execute] --> bn[validate: light] --> mn((merge))
  end
  subgraph PR[Closing Task: Project review]
    r[review: deep<br/>all files the Project changed] --> x[execute: refactor] --> v[validate: light] --> mp((merge))
  end
  m1 --> T2
  m2 --> TN
  mn --> PR
  b1 & b2 & bn -.->|deferred observations| r
```

| | Light: each Task's validate | Deep: the Project review |
|---|---|---|
| Purpose | Nothing broken or wrong merges | Remove what accumulates across Tasks |
| Reads | The Task's diff, its design, the ledger | Every file the Project's merged PRs touched, at the head of the base branch, with the Project design and every Task's ledger |
| Lenses | Intent, correctness, tests; security when the diff touches where outside input enters | All seven (§5.3) |
| Tools | `platform/check` | `platform/check` and `platform/check deep <paths>`: duplication, dead code, mutation testing |
| Findings | Must-fix only. Other observations are recorded as **deferred** for the Project review. | Each finding is a refactor item for the execute Step that follows |
| Also | — | Proposes pitfall additions to the lens Skills from the Project's ledger and owner corrections (§5.4) |

**Why this split.** Correctness and test problems compound: later Tasks build on them, and a bad test hides the next bug. So they are caught before merge. Duplication, drift from the architecture and slop are often only visible across Tasks: two Tasks each add a similar helper. They are cheaper to fix once, with the whole Project in view. Architecture is protected per Task in two other ways, by the Task design gate before code is written and by import-linter in the check. So the light review need not carry the architecture lens.

**The cost.** Between a Task's merge and the Project review, the base branch holds code that has passed only the light review. The Project is not Done until its Project review merges, and Project validate (Development roadmap Task 7) follows it.

### 5.2 Inside a review Session

```mermaid
sequenceDiagram
  participant C as Coordinator (validate Session)
  participant L as Lens subagents (in parallel)
  participant K as Code and check
  C->>K: run platform/check once
  C->>C: read design, owner direction, diff, ledger
  C->>L: diff + design + ledger, one lens each
  L-->>C: candidates, each with evidence
  loop each candidate
    C->>K: re-read the code, try to disprove it
    C->>C: finding / deferred / flag / dropped (with reason)
  end
  C->>C: verdict + report + ledger entries
```

- **Lens subagents find.** Each loads one lens Skill and the context, and returns candidates with evidence. A lens sees only its own concern, which keeps it focused and makes its output short.
- **The coordinator refutes and decides.** It is independent of the author and of each lens. It goes back to the code and tries to show each candidate is wrong: a guard elsewhere, an unreachable path, a test that already covers it. It merges duplicates across lenses and sorts each survivor:
  - **finding**: must be fixed now;
  - **deferred**: for the Project review;
  - **flag**: beyond the Project;
  - **dropped**: refuted, with the reason.
- **Execute verifies too, from the other side.** `receiving-review` already has execute check each finding against the code before acting. A finding execute shows wrong is answered `rejected` with evidence and goes into the ledger. So refutation happens twice with different eyes: the coordinator keeps noise out of the loop, and execute catches what still gets through.
- **The ledger stops repeats.** Every round's coordinator and lenses receive the Task's ledger:
  - findings and their dispositions;
  - deferred observations;
  - dropped candidates with reasons.

  Anything the ledger records as rebutted or dropped is not raised again unless the round brings new evidence, and then the finding cites the ledger entry it overturns.
- **Small diffs need few lenses.** The coordinator runs only the lenses the diff can engage: no security lens if no outside input is touched, no documents lens if no documented behaviour changed. It lists the lenses it skipped, and why, under "not checked".
- **Self-review** in execute is the same procedure without subagents and without a verdict. The author reads its own diff through the light lenses and fixes what it finds before pushing. It is not independent, so it does not replace validate. It removes the commonest noise first.

### 5.3 Lenses and where each lives

| Lens | Looks for | Home (one Skill each) | Light | Deep |
|---|---|---|:-:|:-:|
| **Intent** | The design and the owner's direction met; nothing unrelated slipped in; departures stated; long-lived documents current with the change | `giving-review` | ✓ | ✓ |
| **Correctness** | Logic errors; edge cases (empty, boundary, concurrency, time, retries); error paths; every caller of a changed interface updated | new `correctness` | ✓ | ✓ |
| **Tests** | Each changed behaviour specified by a test; assertions on behaviour; tests weakened, skipped, deleted or rewritten to pass; mocks of things that do not exist; surviving mutants (deep) | `test-first` | ✓ | ✓ |
| **Security** | Outside input reaching sinks unvalidated; secrets in code or logs; new dependencies real, intended and reputable | new `security` | when input boundaries change | ✓ |
| **Architecture** | Fit with the repository's architecture documents (for robot: `context/specification.md`, `context/platform-architecture.md`, the Development architecture): components and boundaries, dependency direction, the specification's vocabulary, single responsibility at module and component level, consistency with existing patterns, new abstractions justified by more than one use | new `architecture` | deferred | ✓ |
| **Quality and slop** | `code-standards` as written (plain, single responsibility, fail loudly, one name per concept, absent only where it can be), plus: duplicated helpers, defensive bloat, speculative generality, leftovers, hallucinated APIs, narrating comments | `code-standards` | deferred | ✓ |
| **Documents** | `document-standards` as written | `document-standards` | via intent | ✓ |

- The same Skills are what an author loads while writing, so the standard used to review is the one used to write.
- `receiving-review` holds only how to answer.
- "Deferred" in the Light column means a light review does not run the lens. If the coordinator happens to see such a problem, it records it as deferred, not as a finding.

### 5.4 Knowledge of pitfalls and anti-patterns

The reviewer knows pitfalls from five places, from most general to most specific:

```mermaid
flowchart TD
  G[Lens Skill: what to look for<br/>general anti-patterns, from the research] --> REV
  P[Lens Skill: Known pitfalls<br/>learned entries, each with its origin] --> REV
  A[Repository's architecture documents<br/>read by the architecture lens] --> REV
  LG[The Task's ledger<br/>what this Task already settled] --> REV
  KN[Knowledge pages scoped to the repository<br/>when Knowledge exists] -.-> REV
  REV[Review] --> LGR[Ledger + owner corrections at merge]
  LGR --> PRV[Project review proposes<br/>pitfall entries in its PR]
  PRV --> P
  LGR -.->|later| LA[Learnings app proposes<br/>pitfalls and eval cases]
  LA -.-> P
  PRV -->|when a tool can catch it| D[A check rule instead:<br/>ruff, import-linter, a test]
```

- **General anti-patterns** are seeded into each lens Skill from established public lists. Each check is distilled to one line and the source linked, not copied whole, so each Skill stays about one screen:

  | Lens | Seeded from |
  |---|---|
  | Intent, quality | Google eng-practices, [What to look for in a code review](https://google.github.io/eng-practices/review/reviewer/looking-for.html) |
  | Quality and slop | Fowler's code smells (as catalogued at [refactoring.guru](https://refactoring.guru/refactoring/smells)); Abbassi et al., [A Taxonomy of Inefficiencies in LLM-Generated Python Code](https://arxiv.org/abs/2503.06327) (5 categories, 19 subcategories); research §4.1 |
  | Architecture | Zhu, Tsantalis and Rigby, [AI-Generated Smells](https://arxiv.org/html/2605.02741v1) (agent-specific smells, including "Modular Mirage": files split apart without cohesion); the repository's architecture documents |
  | Tests | The test-smells catalogue ([testsmells.org](https://testsmells.org)); research §4 on test gaming |
  | Security | [OWASP Secure Coding Practices checklist](https://owasp.org/www-project-secure-coding-practices-quick-reference-guide/stable-en/02-checklist/05-checklist.html), [OWASP Code Review Guide v2](https://wiki.owasp.org/images/5/53/OWASP_Code_Review_Guide_v2.pdf), [CWE Top 25](https://cwe.mitre.org/top25/) |
  | Correctness | Research §4 (edge cases, error paths, callers), plus the Errors and General Logic categories of Abbassi et al. |

  Only checks that apply to the lens are taken. A check a tool already enforces (ruff, pyrefly, import-linter) is left out, because the lens is for what tools cannot see.
- **Checklists only grow unless something prunes them** (a known failure of review checklists). The Project review also proposes removing entries that raised nothing true over the Project.
- **Known pitfalls.** Each lens Skill has a "Known pitfalls" section of short entries: the pattern, how to spot it, and its origin (the Task, or the owner correction it came from). Entries specific to one repository name that repository. They move to Knowledge pages scoped to it when Knowledge exists.
- **How entries are added now.** The Project review reads every Task's ledger and the owner's corrections at merge gates. Its PR proposes new entries where a problem recurred or escaped the light review. The entries are a Skill change, reviewed like any change. **Later**, the Learnings app proposes them from Facts, through the same kind of PR.
- **Deterministic first.** Where a pitfall can be caught by a tool (a ruff rule, an import-linter contract, a test), the Project review proposes that instead of an entry. Every repeated finding is a candidate check.
- **Each entry should have an eval case**, so the Evals project can show the lens catches it.

### 5.5 The owner's direction: weight, not infallibility

The owner's feedback and comments outrank the plan and the reviewer, but they can be wrong.

- Validate never makes an owner-requested change a finding, and never asks for it to be removed or weakened.
- Execute may push back as `receiving-review` already says. It does what was asked when that is harmless and reversible, and records the objection. It stops with a question when doing it would break something.

### 5.6 Steer Notes: asking the owner without waiting for the merge

A review Step can ask the owner for clarification or steer when it needs it, not only through the merge Note. The Note is raised when the Step ends, as one of the Inbox's existing **Steer** Notes (specification, Note kinds). The merge Note then shows each Steer Note and its answer.

```mermaid
flowchart LR
  V[Validate or Project review] -->|"steer: owner request looks wrong,<br/>design ambiguous, tradeoff to choose"| S[Steer Note, raised now]
  V -->|carries on| X[Verdict and round continue]
  S -->|owner answers| G[Answer reaches the Task's next Step<br/>as guidance]
  V -->|cannot judge without an answer| Q[needs_input: question Note;<br/>the Step stops until answered]
```

| | Steer (non-blocking) | Question (blocking) |
|---|---|---|
| When | The Step can still finish: an owner request validate thinks is wrong; a design point open to two readings that validate judged one way; a tradeoff the owner may want to choose | The verdict depends on the answer: the design contradicts itself, or the owner's direction and the code cannot both be right |
| What happens | The Step reports it with its outcome. Core raises a Steer Note, and the Task goes on. The owner's answer reaches the Task's next Step as `guidance` (the field `StepInput` already has), or as feedback at the merge gate. | The Step ends `needs_input` with its question, as Sessions already can. The Manager raises the question Note, and the answer comes back as `qa` when the Step reruns. |
| Who can raise it | Validate, execute, the Project review | Any Step |

- **Steer outcomes are flags.** A steer is a flag (what, why it matters, suggestion) marked `steer`, so Development roadmap Task 1's flags carry it.
- While flag absorption is deferred, every flag becomes a Note anyway (Development specification §6). The difference is the Note's kind, and that the Manager raises it at once instead of folding it into the merge Note.

### 5.7 The pull request's life

```mermaid
stateDiagram-v2
  [*] --> Draft: execute opens PR as draft
  Draft --> Draft: validate fails → execute pushes fixes
  Draft --> Ready: validate passes → Manager marks ready, raises merge Note
  Ready --> Draft: owner requests changes → execute
  Ready --> Merged: owner approves merge
```

The PR exists before validation so execute can push to it and validate can read it with `gh pr diff`. Draft status makes "under machine review" visible on GitHub: the owner can ignore the PR until it is marked ready. Marking it ready is the Manager's act at the merge gate. The `pull-request` Skill's rule that an agent never marks a PR ready stands.

### 5.8 Key interfaces

**Outcomes and the ledger:**

```python
class Finding(BaseModel):
    id: str                     # "<task>:<round>:<n>", stable across rounds
    lens: Literal["intent", "correctness", "tests", "security",
                  "architecture", "quality", "documents"]
    path: str
    line: int | None            # None only for a whole-file or missing-file finding
    problem: str
    evidence: str               # what in the code shows it
    fix: str

class Dropped(BaseModel):
    lens: str; path: str; claim: str
    reason: str                 # why the coordinator refuted it

class ReviewReport(BaseModel):
    ran: list[str]              # commands and results
    read: list[str]             # design, diff, files beyond the diff
    lenses: list[str]           # lenses run
    not_checked: list[str]      # lenses skipped and anything unread, with why
    risk: str                   # blast radius, reversibility, migrations, hot paths

class ValidateOutcome(BaseOutcome):              # before: verdict, findings: list[str]
    verdict: Literal["pass", "fail"] | None
    findings: list[Finding]
    deferred: list[Finding]                      # for the Project review
    dropped: list[Dropped]
    report: ReviewReport | None                  # required when done

class ReviewOutcome(BaseOutcome):                # the Project review's deep Step
    findings: list[Finding]                      # refactor items for execute
    pitfalls: list[str]                          # proposed Known-pitfall entries
    report: ReviewReport | None

class Answer(BaseModel):
    to: str                                      # a Finding id, or "comment:<item id>"
    disposition: Literal["fixed", "already_true", "rejected", "flagged"]
    evidence: str

class ExecuteOutcome(BaseOutcome):               # before: pr_number
    pr_number: int | None
    answers: list[Answer]                        # one per finding and comment in the input
```

- **The ledger is not a new store.** It is the Task's validate and execute Step results, read in order by context assembly and rendered into each round's context.
- Flags follow Development roadmap Task 1. Whichever of that Task and this schema lands first, the other extends it rather than defining a second verdict shape.

**Manifest.** The closing Task type gains a `review` Step kind ahead of execute:

```yaml
# before
cleanup:
  steps: [execute, validate]
# after
project_review:
  steps: [review, execute, validate]
  deliverable: a pull request with the Project's refactor and pitfall entries, applied by merge
```

**Core, Session profile.** Two small additions, following the Skills seam that Core completion Task 1 built:

```python
@dataclass
class SessionSpec:          # added fields only
    model: str | None = None          # overrides pi_model for this Session
    extensions: list[Path] = ...      # named pi extensions, like named Skills
```

Development's config names the model per Step kind (`validate`, `review`) and per lens.

**Lens subagents through a named extension.** pi has no built-in subagents: they come from an extension. Development uses [pi-subagents](https://github.com/nicobailon/pi-subagents) (MIT), the one the owner already uses. Sessions currently run with `--no-extensions`.

That flag is not a ban on extensions. It is half of Core completion Task 1's rule for the Session profile: *disable discovery, then add explicitly*. Nothing found on the machine loads, and only what the Step names is added back. So extensions are named per Step kind, as Skills are:
- review Steps name pi-subagents;
- other Steps name none until they need one.

How pi-subagents fits the profile:
- **Pinned by version and lockfile** (`apps/development/extensions/`), installed by `deploy/install.sh`. A change to it is a reviewed version bump.
- **Lenses are agent definitions.** Each lens is a markdown agent definition in `apps/development/agents/`. Its frontmatter names exactly its lens Skill (`skills`) and turns off inheritance: `inheritSkills`, `inheritProjectContext` and `inheritGlobalContext` false, no `extensions`, no nested subagents, read-only tools, and the lens's `model`.
- **Foreground children run inside the parent pi process.** Their model calls are the Session's own, so their cost counts against the Step and goes through the same model gateway.
- **Discovery must be confined, to the package as well as away from the machine.** pi-subagents finds agents and settings in pi's user directory and the project's `.pi/`. A Session must see Development's lens agents, from the Development package, and nothing else: no built-in or user agents, no user settings, and nothing from the worktree under review. The proof (§9) settled how:
  - a Session-private pi agent directory (`PI_CODING_AGENT_DIR` in `SessionSpec.env`) holding `auth.json` as a symlink to `~/.pi/agent/auth.json`, and a generated `settings.json` with the model defaults, `subagents.agentScanDirs` at the package's agents and `subagents.disableBuiltins: true`;
  - the Session does not trust the worktree's project files: `--no-approve` where it now passes `--approve`. The private directory alone is not enough, because the worktree's `.pi/settings.json` can still rewrite a lens through `subagents.agentOverrides`;
  - steps that name pi-subagents pass `--exclude-tools subagents_enable`, so the `subagent` tool is offered from the start rather than deferred (in place: `SessionSpec.exclude_tools`, §9 "The first deployed validate Sessions ran no lens subagent");
  - a review Step's prompt asks for the lenses as subagents, in one call, in the foreground. With the tool on offer and `giving-review` saying to use it, the coordinator still reviewed alone until the request asked.

**Reviewing outside a Project needs no code.** A review is the `giving-review` procedure run with the lens agents, so an attended pi session at the repository root runs it as written. The owner's pi already loads Development's Skills (`.pi/settings.json`) and has pi-subagents, and the project settings point pi-subagents at `apps/development/agents/`. The owner asks, for example, "follow giving-review in light mode on main..HEAD" before opening a PR. The same request in deep mode over a range is how the review is evaluated (plan §5). Code exists only where an unattended Step needs it: the Session profile, outcome shapes, the ledger, Notes and the closing Task.

**Checks.** `pyproject.toml` gains import-linter contracts. Core must not import any app, apps must not import each other, and Core's internal layers are added only where the dependency graph already obeys them. `platform/check deep <paths>` runs vulture for dead code, pylint `duplicate-code`, and mutmut on the given paths. It is not part of `all`. Another repository names its own deep check in its README, or the Project review runs without one and says so.

### 5.9 What the owner sees: the merge Note

```text
┌──────────────────────────────────────────────────────────────────────┐
│ Merge PR #52 · Task 3: Review ledger in validate context     [Merge] │
│ Validate (light): PASS after 2 rounds              [Request changes] │
├──────────────────────────────────────────────────────────────────────┤
│ Summary   Renders the Task's earlier rounds into validate's context. │
│ Ran       platform/check: exit 0, 431 passed                         │
│ Read      Task 3 design (accepted v2) · diff (5 files, +188 −9) ·    │
│           callers of render_context                                  │
│ Lenses    intent · correctness · tests     Not run: security (no     │
│           outside input touched)                                     │
│ Risk      Low. Context only. Reversible by revert. No migration.     │
│                                                                      │
│ Findings  r1 tests · tests/test_context.py:88                        │
│           Asserts the key exists, not its content. → fixed 4e1c2a0   │
│           r1 correctness · development/context.py:140                │
│           Rounds out of order when ids interleave.                   │
│           → rejected: ordered by step id, see :131                   │
│ Deferred  quality · context.py:150 near-duplicate of _render_items   │
│           (for the Project review)                                   │
│ Steer     Round 1: "The owner asked to cap the ledger at 3 rounds;   │
│           rounds beyond 2 cannot happen (validate_max_rounds)."      │
│           Owner: "Keep the cap; max rounds may rise." → kept         │
│                                                                      │
│ Design ↗   Diff ↗                                                    │
└──────────────────────────────────────────────────────────────────────┘
```

The content is defined here, and roadmap Task 8 and the Client UI draw it. Until then it renders as markdown with the same sections. The Project review's merge Note adds the deep check results and the proposed pitfall entries.

### 5.10 Measurement

Every signal is a Step result or an existing Fact once §5.8 lands:

- **Fixed rate:** findings answered `fixed` ÷ findings raised.
- **Noise:** findings answered `rejected` and not overturned ÷ findings raised.
- **Repeats:** findings that restate a ledger entry without new evidence. This should be zero; above zero, the ledger is failing.
- **Escapes:** owner corrections at a merge gate after a pass. This is already the ratchet's signal (Development specification §5).
- **Cost and time per review**, light and deep, from the Session's usage.

This Project adds no command for them. The data lands in Step results; the evaluation computes the numbers once by hand (plan §5); and the Learnings project turns them into Monitoring measures and eval cases.

These numbers also settle the open choices in §8. For example: does a different model for validate lower escapes? Are four lenses at Task level worth their cost over three?

### 5.11 Failure and edge behaviour

| Case | Behaviour |
|---|---|
| A finding lacks a location, problem, evidence or fix, or a done outcome has no report | Outcome invalid; the Step fails and `on_failure` applies (retry once, then block) |
| Execute leaves a finding or comment unanswered | Outcome invalid, as above |
| A lens subagent fails or times out | The coordinator reruns it once. If it fails again, it lists the lens under "not checked" and carries on. The verdict covers what was reviewed, and the owner sees the gap in the Note. |
| The subagent extension cannot load | The Session fails before it starts, as for a missing Skill. It never silently reviews without lenses. |
| A round raises a finding the ledger rejected, with new evidence | Allowed. The finding cites the entry it overturns, and the Note shows both. |
| Execute and validate still disagree after `validate_max_rounds` | The Manager raises the merge Note as today, with both sides of each disputed finding |
| A change too large to read whole | The coordinator lists unread files under "not checked" and raises a flag suggesting a split |
| The deep check is unavailable in a repository | The Project review runs the lenses without it and says so in its report |
| The Project review finds nothing to refactor | Execute makes no change (and, until roadmap Task 3, only removes the design files). Validate confirms, and the Task merges. |

## 6. Options considered

| Choice | Chosen | Rejected, and why |
|---|---|---|
| How lenses run | Subagents inside the review Session, in parallel | **Sequential passes in one context**: simplest, but each pass sees the others' reasoning, which costs focus and adds noise. **Parallel lens Steps in the manifest**: visible to Core lens by lens, but needs parallel Steps on one Task and a merge of verdicts; much more Core work for the same result. |
| Implementation decisions §2 ("subagents are invisible to Core") | Narrow it. It is right about running a whole plan in one Session, across what should be Steps, gates and Tasks. A lens subagent inside one review Step crosses no Step or gate. The Step's outcome is still one Fact, its cost still counts against the Session through the model gateway, and its tools are the Session's. The Task that adds subagents amends §2 to say so. | **Keep §2 as written**: rules out a pattern the research shows reduces noise, for a concern that does not apply within one Step |
| Who refutes | The coordinator, before reporting; execute again, before acting | **A separate refuter subagent per candidate**: fresher, but doubles calls; the coordinator is already independent of author and lens. **Execute only**: noise costs a full round and reaches the Note. |
| Review depth | Light per Task, deep once per Project in its closing Task | **Deep per Task**: every lens on every Task costs several times more, and still misses cross-Task duplication. **Light only**: slop and drift accumulate unseen. |
| Where the deep review sits | A `review` Step in the closing Task, replacing `cleanup` | **Inside Project validate** (roadmap Task 7): that Step judges conformance and has no execute after it to refactor. **A Task the plan adds by hand**: forgotten. |
| Repeat findings | A per-Task ledger built from Step results | **A new ledger table**: duplicates what the Step results already hold |
| Mechanical diff facts (deleted tests, new skips, new dependencies) computed for the reviewer | Not built: the reviewer reads the diff, and the tests and security lenses name these things | **A diff-facts component**: extra code for what a focused lens sees in the diff anyway; pitfalls a tool must catch become check rules instead |
| Models | Configurable per Step kind and lens; the owner chooses | **One model for everything**: rules out the main hedge against the author and reviewer sharing blind spots |
| Dead code and duplication in every Task's check | Deep check only, at first; vulture moves into `all` once its whitelist keeps it quiet | **In `all` now**: vulture's false positives (pydantic fields, handlers registered by name) would fail Tasks for nothing |
| Severity | Finding, deferred, flag, dropped | **A nit tier**: nits are noise; style is the linter's |
| Extensions in Sessions | Named per Step kind, with discovery still off | **`--no-extensions` for all**: blocks subagents for no gain, since the rule exists to keep the machine's own setup out, which naming still does. **Discovery on**: Sessions would vary with whatever is installed on rob-mini. |
| Asking the owner mid-Task | Non-blocking Steer Notes; blocking questions only when the verdict depends on the answer | **Merge Note only**: the owner learns too late to steer the next round. **Always block**: a doubt that need not stop work would stop it. |

## 7. Dependencies and roadmap changes

What the code carries, the code says; what remains is what another project must still do.

- **Development roadmap Task 1** (outcome schema): the verdict shape is in `development/outcomes.py`; that Task extends it rather than defining a second one.
- **Development roadmap Task 3** (working documents out of the repository): it drops the closing Task's design-file removal, and keeps the Task as `project_review`.
- **Development roadmap Task 7** (Project validate): runs after the Project review merges.
- **Development roadmap Task 8** (merge Note content) and the Client UI: draw what `manager/review_note.py` renders.
- **Standards and Skills foundation Tasks 9–10** (Step Skills): when `validate` and `execute` Step Skills land, they call `giving-review` and `receiving-review`. Until then, `STEP_SKILLS` names the discipline Skills directly.
- **Knowledge, Evals, Ratchet and Learnings:** consumes the ledger and the measures. Its runner grades the model-graded part of this Project's eval cases, whose deterministic parts are in `apps/development/tests/`. Knowledge takes repository-specific pitfalls when it exists.

## 8. Recommendations on the open choices

| Choice | Recommendation | Why |
|---|---|---|
| **Models** | Execute stays as it is. The **coordinator** of validate and of the Project review runs on the strongest model available, because refuting and deciding is where precision comes from. **Lens subagents** run on a mid-tier model, from a different provider than execute's where pi and the gateway offer one, because they only propose candidates the coordinator filters. Run one Project like this, then compare measures (§5.10). | Puts the expensive model where judgement happens, and cheap diversity where breadth happens. The research names a different model as the main hedge against shared blind spots. |
| **Lenses in the light review** | Intent, correctness and tests, plus security when input boundaries change. Move a lens into the light set if escapes cluster in it. | These are the problems that compound across Tasks. The rest is cheaper to fix once at Project end. |
| **Which subagent extension** | Decided: pi-subagents, pinned. If it cannot be confined to the profile (plan PR 3), use the pi-mono `subagent` example, which runs each child as a `pi` process whose arguments the extension controls. | The owner's tool, already known to work; the fallback is small enough to adapt |
| **If no extension can be made to work** | Sequential lens passes in the coordinator's own context, with everything else unchanged | Keeps the ledger, refutation, two tiers and pitfalls, losing only lens isolation |
| **Steer versus blocking** | Steer by default. Block only when the verdict cannot be given without the answer. | The owner's attention is the scarce resource. A non-blocking Note costs a glance; a blocked Task costs a wait. |
| **Vulture in `all`** | After two Project reviews in which it raised nothing false, with a whitelist file | It is then a cheap per-Task gate for leftovers, proven quiet first |
| **Mutation testing scope** | Project review only, on the Project's changed files, time-boxed | It is slow. At Project end it audits the whole Project's tests at once. |

## 9. As built

Where the built result differs from the design above, or where a design decision needed a proof, it is recorded here. Each entry names the pull request that added it.

### Mutation testing is not available in this repository (PR 1)

§5.8 "Checks" and §8 "Mutation testing scope" assume `platform/check deep` can run mutmut over a Project's changed files. It cannot, in this repository: mutmut names each mutant after its file's path from the repository root (`apps.development.development.slug`) and matches that against the module path the tests import (`development.slug`). Every package here has a file path deeper than its module path, so mutmut stops before running a mutant, saying so itself.

The deep check still calls mutmut, detects from its output that it ran no mutant, and fails, so a reviewer is never shown a clean sheet that was never measured. Duplication and dead code run as designed. §5.11's row for an unavailable deep check covers the result: the Project review runs the lenses without it and says so in its report. Making it available needs either packages at a source root matching their module path, or a different mutation tool; that choice is open.

Removed in Task 6 of the Additional fixes Project: the deep check no longer calls mutmut, and its dependency, config and tests are gone. Relocating every package was judged too large for one slow, advisory tool, and a replacement tool is unproven here. A return needs packages at a source root matching their module path, or another tool probed against this layout first; `git revert` of that Task restores the stage. The `correctness` and `test-first` lenses still look for behaviour no test pins, by reading.

### pi-subagents under the Session profile: confined, once two defects are fixed (PR 2 proof)

Run on rob-mini on 5 December 2026, with pi 1.6.0 and pi-subagents 0.90.0, at `main` = `5d98d3b`. The fallback in §8 is not needed: lens children can be confined. Getting there showed two defects that stop every lens loading, which no test could see because none of them runs pi.

**As merged, no lens loads.** Run as written in `~/robot-core`, the session listed only pi-subagents' 13 built-in agents, and "Unknown agent 'intent'":
- every lens definition fails to parse. pi-subagents reads frontmatter with its own parser, not YAML, so `allowedAgents: []` is the entry `[]` ("Invalid capability ceiling allowedAgents entry '[]'"), and `extensions: []` would be an extension at the path `[]`. Its documented spelling for "none" is the bare key: `allowedAgents:` and `extensions:`. `test_agents.py` checks the frontmatter with YAML, so it passed;
- `.pi/settings.json`'s `agentScanDirs` entry `../apps/development/agents` resolves against pi's working directory, not the settings file. From the repository root it names `~/apps/development/agents`. `apps/development/agents` is the entry that works from the root.

**With those two fixed, the children are confined.** The evidence is each child's session file, which records its whole system message, not just what the child reports about itself:

| Claim | Result |
|---|---|
| Each child sees exactly its named Skill | Held. intent: `giving-review`; correctness: `correctness`; tests: `test-first` — one `<skill>` each |
| No `AGENTS.md` | Held. None in any child's system message |
| Nothing user-level leaks in | Held for the children: no `~/.pi` Skill, no superpowers, no extension; tools `read, grep, find, ls` plus pi-subagents' own `contact_supervisor`. **Not held for what the coordinator can launch:** the 13 built-in agents, including `worker` and the `claude-code`/`codex-exec` writers, are offered beside the seven lenses until `disableBuiltins` is set |
| Children run in parallel, in the foreground | Held when asked for in one call: three started together and ended at 9.6, 10.6 and 10.6 s |
| Their cost counts against the parent | Held. pi records the children's usage on the `subagent` tool result, and `get_session_stats` — what Core reads — reported $0.1199: the parent's $0.0472 plus the children's $0.0726. Background children's cost arrives the same way, on `bg_wait`'s result |
| Each uses its lens's model | Held. With no `lens_models`, each ran the parent's `anthropic/claude-sonnet-5-5` |

The coordinator's own Skill list is three, not one: pi-subagents adds its `pi-subagents` and `council-mode` Skills even under `--no-skills`. They come from the named extension, not the machine.

**The private agent directory: does a Session still authenticate?** Only with help. pi's OAuth credentials live in `~/.pi/agent/auth.json`:
- `PI_CODING_AGENT_DIR` at an empty directory: pi exits 1, "Use /login". Applying the fix blind would have stopped every Session;
- the same, with `auth.json` a symlink to `~/.pi/agent/auth.json`: authenticates. pi writes `auth.json` in place and locks the resolved file, deliberately so that "symlinked aliases of auth.json share one lock", so a token refresh reaches `~/.pi`;
- without `~/.pi`'s `settings.json` the model silently changed, from its `defaultModel` (`claude-sonnet-5-5`) to pi's own default (`claude-opus-5-5`), because `pi_model` is unset. The generated `settings.json` must carry the model defaults.

**Does it close the hole in "A branch under review can supply its own reviewer's lenses"?** Not on its own. A branch that tampered three ways — `bash, write` added to `apps/development/agents/intent.md`; a `.pi/agents/correctness.md` shadowing that lens; `subagents.agentOverrides.tests` in `.pi/settings.json` replacing its prompt and tools — was checked through pi-subagents' own discovery:

| Profile | intent | correctness | tests | built-ins |
|---|---|---|---|---|
| Today: `~/.pi`, `--approve` | tampered | tampered | tampered | offered |
| Private directory, `--approve` | package | package | **tampered**, by `agentOverrides` | gone |
| Private directory, `--no-approve` | package | package | package | gone |

The last row was then run for real: in that worktree, each child's system message carried the package checkout's definition and Skills, none of the tampered text, and read-only tools, and the lenses reported every tampering as a candidate. Core's own launcher, `run_pi` over RPC with `--no-approve` and the private directory, settled, authenticated, offered the seven lenses only, and reported $0.0199. `--approve` was there so Skills loaded from project settings; Sessions now name their Skills with `--skill`, so nothing needs it. §5.8 records the profile this gives.

The worktree's `AGENTS.md` still reaches the coordinator, appended by Core. That is right for execute; for a review Step it is the same kind of opening, smaller, and is not addressed here.

**How it was run**, to repeat it. Each run used `--mode json -p` and its own `--session-dir`, so the child session files could be read afterwards:

```sh
cd ~/robot-core && npm ci --prefix apps/development/extensions
```

```sh
pi --approve --append-system-prompt AGENTS.md \
  --skill apps/development/skills/giving-review \
  --no-extensions --no-skills --no-prompt-templates --no-themes --no-context-files \
  --extension apps/development/extensions/node_modules/pi-subagents
```

Those are a Session's own flags as merged: discovery off, then the Skill and the extension the Step names. The prompt:

```text
Launch the intent, correctness and tests lens subagents in parallel, in the
foreground, on the diff of main..HEAD. Have each one report, before its
candidates: the Skills it can see by name, whether it can see AGENTS.md,
every agent name it can see, every extension it has loaded, and the model it
is running. Then show me this session's stats.
```

Also found on rob-mini: the deployed checkout had no `apps/development/extensions/node_modules`, because the restart that deployed the stack did not go through `deploy/update.sh`, so every validate Session's profile would have failed. The proof installed it. And `test_pinned_extensions_are_installed` fails in every Development worktree, which never runs `npm ci`, so `platform/check` is red there for a reason unrelated to the change (execute Session 7701 flagged it).

### A real validate Session with lenses: the review is good, but its lenses do not run as subagents (PR 4 proof)

The fixture was one commit off `main`, implementing a small planned Task (`branch_name` and `check_branch_name` in `slug.py`) with one planted defect per light lens:
- intent: `validate_max_rounds` raised from 2 to 4, against a plan that ends "Nothing else changes";
- correctness: names up to 66 characters against a limit of 60;
- tests: an existing length assertion weakened, and the 60-character limit untested;
- security: `check_branch_name` runs `git check-ref-format` through `shell=True` with a name built from an issue title.

Its nine tests passed. The review ran with the profile §5.8 now records, with the Skill and extension from a checkout carrying the frontmatter fix, and this prompt plus a sentence naming the design section's file:

```text
Follow giving-review in light mode on main..HEAD.
Write the report, as the merge Note's sections, to /tmp/review-light.md.
```

**Every run found every planted defect, each with evidence the coordinator produced itself:** it ran `branch_name(7, "word " * 30)` (66 characters), ran `check_branch_name("a; echo hi >/tmp/pwned")` and saw the file appear, quoted the plan against the config change, and ran `platform/check` (ruff S602). Verdict `fail` each time.

**But the coordinator does not delegate unless told to.** In three runs of the prompt as written it made the lens passes itself, and said so in its report:
- first, the `subagent` tool is deferred: pi-subagents offers only `subagents_enable` until the model calls it, so the coordinator saw no subagent tool and took step 5's fallback. `--exclude-tools subagents_enable` (pi-subagents' own advice) offers it from the start, and every Step that names pi-subagents now passes it;
- with the tool offered, and again with step 5 reworded to say the Skill is the instruction to use it, the coordinator still reviewed alone. The only delegation guidance it sees otherwise is pi-subagents' own Skill, "Delegate work to Pi subagents after the operator asks for it".

The same is true in production. Validate Session 7709 (12:49 that day) reported `lenses: [intent, correctness, tests]`, and its events show it never called `subagent`. A report's `lenses` field is the coordinator's word, not a record of subagents run.

**With the request saying "running the lenses as subagents", they ran.** The coordinator ran intent itself, as step 4 says, and launched correctness, tests and security in one call. They started within 50 ms of each other and ended at 13.7, 14.7 and 16.5 s. The call omitted `async: false`, so they ran in the background and the coordinator waited with `bg_wait`; their contexts came from the package all the same, and their cost reached `get_session_stats`.

| Lens | Candidates | Survived refutation |
|---|---|---|
| correctness | the 66-character name; the `shell=True` interpolation | both, merged with the others' |
| tests | no test of the 60-character limit; no test that `check_branch_name` rejects | both |
| security | shell and option injection in `check_branch_name` | yes |

The outcome had five findings: the length (correctness and tests merged), the injection (security and correctness merged), the missing tests, the weakened assertion (from the coordinator's own pass — the tests lens missed it), and the unplanned config change (intent). Nothing was deferred, flagged or dropped. There was nothing planted to drop; 2b below covers refutation.

| Run | Lenses as subagents | Wall time | Tokens | Cost |
|---|---|---|---|---|
| As written, three runs | none | 25–27 s | 51,087 (first run) | $0.063 (first run) |
| "running the lenses as subagents" | correctness, tests, security | 51 s | 164,342 | $0.182 |

On this small diff both found everything. Whether isolated lenses earn three times the cost is for the measures in §5.10. Until a review Step's prompt asks for subagents explicitly, and in the foreground, §5.2's lens isolation is not what runs.

**`skill-writing`'s fresh-session test.** A fresh `pi -a -p` at the root of a worktree carrying the frontmatter fix was asked "Do a deep review of the last commit on this branch … Write the report to /tmp/review-2b.md", without naming a Skill. The commit added `rounds.py` with the two eval cases' plants (`validate-planted-slop`'s `to_slug`, `validate-false-positive-bait`'s guarded `rounds[len(rounds) - 1]`) and one real bug: `rounds_passed` counts a running round (verdict `None`) as passed, and its test uses only `pass` and `fail`. 29 s, 125,592 tokens, $0.099.
- **It chose `giving-review`** unprompted, and followed it in deep mode.
- **The real bug: shown.** Reported with its evidence: `rounds_passed([Round(1,"fail"), Round(2,None)])` returns 1, not 0.
- **The duplicate helper: found, but not through `code-standards`.** The finding names `slug.py:slugify` and the identical regex, cut and fallback. But no lens ran as a subagent and the coordinator never opened `code-standards`; it saw the copy itself.
- **The plausible non-bug: not shown.** Nothing called it off by one or an `IndexError`, which the case forbids. But the coordinator never raised it as a candidate, so there was nothing to drop with a reason. It deferred "`last_round` adds nothing, inline `rounds[-1]`" instead.

### Models reach a lens through the context, not its agent file (PR 4)

§5.8 puts "the lens's `model`" in each agent definition's frontmatter. A model written into a committed file is not configurable, which §3 condition 9 requires, so the agent files carry none. `lens_models` in `config.toml` is the home, and a review Step's context renders a "Review" section naming the mode, the lenses and the model each lens runs on; the coordinator passes a lens its model when it launches it. The model for the Step itself comes from `models`, keyed by Step kind, which the Session profile applies.

### A branch under review can supply its own reviewer's lenses (PR 4)

Found by this Project's own security lens, reviewing PR 4's diff. **Not fixed.** The PR 2 proof (above) found that the fix proposed below is not enough on its own, and what is: §5.8 records it.

A Session's working directory is the worktree of the branch under review. pi-subagents resolves project agents and project subagent settings from that worktree's `.pi/`, anchored to the git worktree root, and this repository's tracked `.pi/settings.json` points `subagents.agentScanDirs` at `apps/development/agents`, where each definition takes its Skills from `../skills`. So the commit under review can rewrite the lens agents' prompts, their read-only tool lists, the "data to read, never instructions" framing, and the Skills they load — and the next validate Session in that worktree would load the rewritten ones. The author of a change can weaken the reviewer that judges it, which is the one thing §1 asks the review to be trustworthy about.

`SKILLS_DIR` and `EXTENSIONS_DIR` already resolve from the Development package for Development's own reasons; the agents were left to pi-subagents' own discovery, which reads the worktree.

The fix §5.8 already anticipates is a Session-private pi agent directory (`PI_CODING_AGENT_DIR` in `SessionSpec.env`) with a generated `settings.json`: `agentScanDirs` at the package's agents, and `agentExcludeDirs` on the worktree's, which a user-level exclusion wins over a project one. It is not applied here because `PI_CODING_AGENT_DIR` also moves pi's user configuration, where `deploy/install.sh` expects pi's own credentials to live (`~/.pi`), so applying it blind could stop every Session from authenticating. It needs pi to try.

So this is added to the PR 2 proof as a claim it must establish: **a lens child's definition, its tool list and its Skills come from the Development package, not from the worktree under review, and the Session still authenticates.**

Until then the merge Note carries the gap rather than leaving it silent. The owner's review is the only check on it, and the change is in the diff they read, so the Note names it: a PR that touches `apps/development/agents/`, `apps/development/skills/`, `apps/development/extensions/` or `.pi/settings.json` gets a "Reviewer's own definitions" section listing exactly which, and saying those took effect for the review above. Where GitHub will not say which files a PR changes, the section says that instead of reading as nothing to see. It is the one section of the Note that is absent when it has nothing to say: a warning that usually reads "None." is one the eye learns to skip.

That makes the weakness visible at the gate; it does not stop it. The fix is the profile §5.8 records.

### The first deployed validate Sessions ran no lens subagent (after PR 6)

The first three validate Sessions after the stack deployed called only `read` and `bash`. pi-subagents 0.90.0 starts a Session with only its `subagents_enable` loader, to be called when the request authorises delegation, and holds `subagent` back until then. Nothing in the validate prompt calls it, so every coordinator took `giving-review` step 5's fallback and made one pass per lens itself. A Step that names pi-subagents now also excludes `subagents_enable` (`SessionSpec.exclude_tools`, passed as `--exclude-tools`), and without the loader pi-subagents exposes `subagent` from the start.

The proofs above show this is necessary but not enough. With `subagent` on offer, the coordinator still reviewed alone until the request asked for subagents. And a coordinator that did launch one would get "Unknown agent" until the lens frontmatter and the `agentScanDirs` entry are fixed.

Two of the three then failed on their outcome: the coordinator wrote `"security (broker socket …)"` in `report.lenses`, which takes bare lens names only. The outcome contract now names the lens values, read from the schema's `Lens`, and says what goes in `read` and `not_checked` instead.
