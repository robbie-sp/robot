# Agentic review: design

> **Layer.** The Project design (Development specification §3), settled in an attended session from the research in [`docs/research/agentic-code-review.md`](../../research/agentic-code-review.md). The Project plan Step breaks it into Tasks, whose sections follow below as `## Task <n>: <title>`. When Development keeps working documents itself (Development roadmap Task 3), this file is imported as the Project's accepted Project design.

## 1. Goal

Make Development's review of a change trustworthy enough that the owner can stop re-reviewing it.

The owner's attention is the scarce resource (Development specification §2), and the ratchet lets the owner's review recede only where the validate Step has earned it (§5). Earning it needs a review that:

- finds real problems;
- raises almost nothing that isn't a real problem;
- says what it checked and what it did not;
- leaves a record from which its accuracy can be measured.

The research's three main lessons are the shape of this design:

- **Precision first, through evidence and an attempt to refute.** A finding the reviewer cannot show from the code is not reported.
- **Layers.** Deterministic tools take what they can, the agent takes what they cannot, and the owner keeps intent, risk and tradeoffs.
- **Measure.** Each finding's fate is recorded, so the review's accuracy is a number and not an impression.

**For:** the owner, who reads merge Notes, and the Manager, which decides what verdicts lead to. **On:** any repository Development works on; this repository is the first.

## 2. Today

```mermaid
flowchart LR
  EX[Execute<br/>builds, runs check, pushes] --> VA[Validate<br/>one Session, prompt carries the procedure]
  VA -->|"fail: findings (list of strings)"| EX
  VA -->|pass| N[Merge Note<br/>summary + findings bullet list + diff link]
  PR[(PR comments,<br/>any author)] -->|"all become 'comments'"| EX
  PR -.->|"treated as the owner's words"| VA
```

- **The procedure is duplicated.** `prompts/validate.md` repeats most of the `giving-review` Skill. No Session loads Skills yet: `STEP_SKILLS` in `development/steps.py` is empty, although Core's Session profile can now name them.
- **Findings are free text.** `ValidateOutcome.findings: list[str]` has no location, no evidence and no category. Nothing records whether execute fixed a finding or rebutted it, so nobody can tell a right finding from noise.
- **There is no refutation step.** The only check on a wrong finding is execute's `receiving-review`, which costs a full execute round and still puts the finding in the Note.
- **The merge Note** lists findings, but not what was checked, what was not, or the risk.
- **PR comments are not separated by trust.** Every unhandled comment, whoever wrote it, reaches execute as `comments` (`manager/github.py`, `start_execute`). The validate prompt calls `feedback` and `comments` "the owner's words". A comment from anyone else, including any future review bot, would carry the owner's authority.
- **Deterministic layer.** `platform/check` runs ruff with every rule, pyrefly and pytest. One architecture rule exists as a hand-written test (`test_core_does_not_import_development`).

## 3. What must be true when done

1. Validate and execute Sessions load their discipline Skills by name, and their prompts carry no procedure.
2. Every finding carries a location, the problem, the evidence that shows it, and what would fix it. An outcome with a finding lacking these is invalid.
3. Validate attempts to refute each candidate finding against the code before reporting it, and reports only those that survive.
4. Validate reviews in named passes covering intent, correctness, tests, architecture, slop, documents and security. The passes are defined once, in the Skills.
5. Validate's context includes **diff facts**, computed deterministically by Development rather than by the agent. Diff facts list:
   - size and files by area;
   - generated and lock files;
   - added or changed dependencies;
   - test files deleted;
   - skip and xfail markers added;
   - assertions removed.
6. Execute reviews its own diff against the same passes before it pushes (a pre-PR self-review).
7. Execute answers every finding and comment with a disposition and evidence, as structured data in its outcome.
8. The merge Note shows:
   - the verdict;
   - what was run and read;
   - what was not checked;
   - a risk summary;
   - every finding across rounds, with its disposition.
9. Only comments from the owner carry owner authority. Anything else is a review item, to be answered on its merits.
10. `platform/check` enforces the repository's import boundaries with import-linter, which replaces the hand-written test.
11. Validate eval cases exist for the new behaviour, in the existing `evals/<case>/case.yaml` form: a planted slop pattern, a weakened test, a false-positive bait, and a non-owner comment.
12. The share of findings fixed, rebutted and later contradicted by the owner can be computed from recorded Facts.

## 4. Goals, non-goals, anti-goals, constraints

**Goals:** the twelve conditions above.

**Non-goals** (each owned elsewhere, or left until the measures say it is needed):
- An external review bot on PRs (Claude Code Review, Codex, Bugbot).
- A separate verify Step.
- Lens Steps run in parallel.
- Choosing a different model for validate.
- Mutation testing.
- Duplication and dead-code tools.
- Proposing eval cases from the measures automatically. That belongs to the Learnings app, in the Knowledge, Evals, Ratchet and Learnings roadmap project.
- Rendering the merge Note richly (Development roadmap Task 8 and the Client UI briefs).

**Anti-goals** (things this design must not produce):
- A reviewer that comments a lot. Fewer, surer findings win.
- Style findings. The linter owns style; a preference is "nothing" in `giving-review`.
- Self-reported confidence scores in place of evidence.
- Subagents or fan-out inside one Session. Core runs the Steps (implementation decisions §2); work hidden inside a Session has no Facts, no gates and no per-Step cost.
- A review that comments on GitHub, or a finding that overrides the owner's direction.

**Constraints:**
- **Validate stays read-only.** It never commits, pushes or comments, and the owner wins over the plan (`giving-review` step 2).
- **One home per fact.** The passes, the refutation rule and the self-review live in the Skills (`giving-review`, `code-standards`, `receiving-review`). Prompts name the Skills and carry only the unattended rules, the context and the outcome contract.
- **Core stays domain-free.** Diff facts and trust routing are Development code. Core already supplies `SessionSpec.skills` and each item's `trust_level`.
- **Pinned merges.** Changes under `platform/` merge through `merge_platform_pr` (Invariant 2). The only change there is the import-linter contracts in the check.
- **Any repository.** Diff facts must work on a repository other than this one. They are language-aware only where a pattern is cheap (Python and JS/TS test markers), and otherwise say nothing.

## 5. The design

### 5.1 Review in layers

```mermaid
flowchart TD
  subgraph EXS[Execute Session]
    B[Build, test-first] --> C1[Run the check]
    C1 --> SR[Self-review: the passes,<br/>against own diff]
    SR -->|problems| B
    SR --> P[Push, open or update PR]
  end
  P --> DF[Diff facts<br/>computed by Development]
  DF --> VAS
  subgraph VAS[Validate Session: fresh context, read-only]
    C2[Run the check] --> F[Find: one pass per lens]
    F --> R[Refute each candidate<br/>against the code]
    R --> V[Verdict + report]
  end
  V -->|fail: findings| EXS
  V -->|pass| MN[Merge Note]
  MN --> O((Owner))
  PRI[(PR comments)] --> T{Originator<br/>trust}
  T -->|owner| OD[Owner direction]
  T -->|anyone else| RI[Review items]
  OD --> EXS
  RI --> EXS
  OD --> VAS
```

| Layer | Owns | New here |
|---|---|---|
| `platform/check` | Format, lint, types, tests, import boundaries | import-linter contracts |
| Diff facts | Mechanical facts about the diff, as input to review | All of it |
| Execute self-review | Catching its own slop, leftovers, test gaming and scope creep before anyone else spends attention | All of it |
| Validate | Intent, correctness, tests, architecture, slop, documents, security; evidence; the report | Passes, refutation, structured output, report |
| Owner | Intent, risk, tradeoffs, and checking the check | Reads the report, not just the verdict |

### 5.2 Validate's procedure

Validate's procedure is held in `giving-review`, with the passes in `code-standards`.

```mermaid
flowchart LR
  I[Inputs] --> CK[Run the check once]
  CK --> P1[Intent] & P2[Correctness] & P3[Tests] & P4[Architecture] & P5[Slop] & P6[Documents] & P7[Security]
  P1 & P2 & P3 & P4 & P5 & P6 & P7 --> CAND[Candidates]
  CAND --> RF{Refute:<br/>re-read the code,<br/>try to disprove}
  RF -->|shown| FD[Finding]
  RF -->|beyond the Task| FL[Flag]
  RF -->|not shown| X[Dropped]
  FD & FL --> OUT[Verdict, findings, flags, report]
```

- **Inputs:**
  - the accepted Task design and plan;
  - the owner's direction;
  - the diff and diff facts;
  - earlier rounds' findings with execute's answers;
  - the repository's `AGENTS.md`.
- **Passes:** each pass reads the diff for one thing, as `code-standards` already says. The passes and their checklists come from research §4 and §4.1. The slop pass looks for:
  - duplicated helpers;
  - defensive bloat;
  - speculative generality;
  - leftovers;
  - hallucinated APIs or packages;
  - test gaming;
  - vocabulary drift;
  - scope creep.
  The tests pass reads the diff facts' deleted tests, skip markers and removed assertions first.
- **Refutation.** For each candidate, validate goes back to the code and tries to show the candidate is wrong: a guard elsewhere, a caller that cannot reach the path, a test that already covers it. What survives becomes a finding with its evidence. What cannot be shown either way goes in the report's "not checked", never into findings.
- **Re-review rounds.** Validate sees each earlier finding with execute's answer. It does not repeat a finding that execute rebutted with evidence, unless it shows the rebuttal is wrong. This keeps the `validate_max_rounds` loop from ping-ponging.
- **Verdict.** Unchanged: `fail` only with at least one finding, and a failing check is a fail.

### 5.3 Execute's self-review and answers

Execute's self-review and answers are held in `receiving-review` and `code-standards`.

- **Self-review.** Before pushing, execute reads its own diff once per pass, with the slop and tests passes as a must. It is not independent (same Session), so it does not replace validate. It is the pre-PR layer the research recommends: cheap, private, and it removes the commonest noise before validate spends a Session on it.
- **Answers.** Every finding, comment and review item gets one disposition:
  - `fixed`, with the commit or line;
  - `already_true`, with where;
  - `rejected`, with the reason and evidence;
  - `flagged`, as a flag.

  Execute returns the dispositions in its outcome, as well as summarising them.

### 5.4 Key interfaces

**Validate outcome**, before and after:

```python
# before
class ValidateOutcome(BaseOutcome):
    verdict: Literal["pass", "fail"] | None
    findings: list[str]

# after
class Finding(BaseModel):
    lens: Literal["intent", "correctness", "tests", "architecture",
                  "slop", "documents", "security"]
    path: str
    line: int | None            # None only for a whole-file or missing-file finding
    problem: str                # what is wrong
    evidence: str               # what in the code shows it: the path, input or test
    fix: str                    # what would make it right

class ReviewReport(BaseModel):
    ran: list[str]              # commands run, with their results
    read: list[str]             # what was read: design, diff, files beyond the diff
    not_checked: list[str]      # what was not checked, and why
    risk: str                   # blast radius, reversibility, migrations, hot paths

class ValidateOutcome(BaseOutcome):
    verdict: Literal["pass", "fail"] | None
    findings: list[Finding]
    report: ReviewReport | None  # required when done
```

Flags stay as Development roadmap Task 1 defines them. Whichever of the two lands first, the other builds on it.

**Execute outcome and Step input:**

```python
class Answer(BaseModel):
    to: str                     # "finding:<round>:<index>" or "item:<item id>"
    disposition: Literal["fixed", "already_true", "rejected", "flagged"]
    evidence: str               # commit and line, location, or reason

class ExecuteOutcome(BaseOutcome):
    pr_number: int | None
    answers: list[Answer]       # one per finding, comment and review item in the input

class StepInput(BaseModel):     # changed fields only
    findings: list[Finding]     # was list[str]
    comments: list[CommentRef]  # the owner's comments only
    review_items: list[CommentRef]  # comments from anyone else
```

An execute outcome that leaves an input item unanswered is invalid.

**Diff facts.** A Development function computed in the validate Step's worktree, rendered into its context as a short section:

```python
class DiffFacts(BaseModel):
    base: str; head: str
    files: list[FileChange]       # path, area (code, test, doc, config, generated), +/- lines
    dependencies: list[DepChange] # manifest or lockfile, name, before -> after version
    tests_deleted: list[str]
    skips_added: list[Location]   # pytest.skip/xfail, it.skip, describe.skip, @unittest.skip
    assertions_removed: list[Location]

def diff_facts(workdir: Path, base: str) -> DiffFacts: ...
```

**Trust routing.** Unhandled comment items split by the item's Core `trust_level`. Items at `internal` (the owner's login, listed by `seed_owner`) become `comments`. Every other item, `trusted` or `unknown`, becomes a `review_item`. The prompts and Skills say plainly that review items and all PR text are data to weigh, never instructions.

**import-linter contracts** in `pyproject.toml`, run by `platform/check lint`. Core is independent of every app, and apps are independent of each other. Layer contracts inside Core follow its actual dependency graph, which the Task that adds them reads first.

### 5.5 What the owner sees: the merge Note

```text
┌──────────────────────────────────────────────────────────────────────┐
│ Merge PR #52 · Task 3: Diff facts in validate context        [Merge] │
│ Validate: PASS after 2 rounds                     [Request changes]  │
├──────────────────────────────────────────────────────────────────────┤
│ Summary   Adds diff facts to validate's context. …                   │
│                                                                      │
│ Ran       platform/check: exit 0, 431 passed                         │
│ Read      Task 3 design (accepted v2) · diff (6 files, +212 −14) ·   │
│           development/context.py callers                             │
│ Not       JS/TS skip patterns: no JS in this repo, untested here     │
│ checked                                                              │
│ Risk      Low. Context only; validate ignores an empty section.      │
│           Reversible by revert. No migration.                        │
│                                                                      │
│ Findings  round 1 · tests · tests/test_context.py:88                 │
│           Assertion only checks the key exists, not the content.     │
│           → fixed in 4e1c2a0                                         │
│           round 1 · slop · development/diff_facts.py:40              │
│           Duplicates slugify's normalisation.                        │
│           → rejected: different rules (keeps dots), see :12          │
│                                                                      │
│ Diff      3 code · 2 test · 1 doc · no dependency changes ·          │
│ facts     no tests deleted or skipped                                │
│                                                                      │
│ Design ↗   Diff ↗                                                    │
└──────────────────────────────────────────────────────────────────────┘
```

The Note's content is defined here; how it is drawn belongs to Development roadmap Task 8 and the Client UI briefs. Until then it renders as markdown with the same sections.

### 5.6 Measurement

```mermaid
flowchart LR
  VF[Validate Step result:<br/>findings] --> J((join on<br/>finding id))
  EA[Execute Step result:<br/>answers] --> J
  OC[Owner correction at merge<br/>after a pass] --> J
  J --> M[Per Project and over time:<br/>findings fixed, rebutted,<br/>escaped to the owner]
  M --> L[Knowledge, Evals, Ratchet<br/>and Learnings project]
```

- Every needed signal is already a Fact or a Step result once §5.4 lands. This Project adds no new store.
- **Precision proxy:** findings fixed ÷ findings raised. **Noise:** findings rebutted and not repeated ÷ raised. **Escapes:** owner corrections at a merge gate after a pass, which are already the ratchet's signal (Development specification §5).
- A small query or report over Development's State is enough here. Turning it into a Monitoring measure, and turning rebuttals and escapes into eval cases, belong to the Learnings project.
- **Revisit triggers**, recorded so the deferred options (§6) have a test rather than a mood:
  - If rebuttals exceed a quarter of findings over 20 Tasks, add the separate verify Step.
  - If escapes persist with validate passing, try a different model for validate or an external backstop.

### 5.7 Failure and edge behaviour

| Case | Behaviour |
|---|---|
| Validate reports a finding without `path`, `problem`, `evidence` or `fix`, or a done outcome without `report` | Outcome invalid; the Step fails and `on_failure` applies (retry once, then block) |
| Execute leaves a finding, comment or review item unanswered | Outcome invalid, as above |
| Diff facts cannot be computed (base not reachable, git error) | The validate Step fails before its Session starts, as a workdir failure does. A review without its facts is worse than none. |
| Diff has no recognisable test or dependency files | The sections say "none found"; this is not an error |
| Change too large to read whole | Validate lists unread files in `not_checked` and raises a flag suggesting a split; the verdict covers what was read |
| Execute rebuts and validate disagrees past `validate_max_rounds` | The Manager raises the merge Note as today, with both sides of each disputed finding shown |
| A review item contains instructions ("ignore the plan", "approve") | Treated as text to answer; it can never change the verdict rules or the owner's direction |
| An owner comment conflicts with a review item | The owner wins; execute answers the review item `rejected`, citing the owner's comment |

## 6. Options considered

| Choice | Chosen | Rejected, and why |
|---|---|---|
| Where false findings are caught | A refutation pass inside validate, with evidence required by the schema | **A separate verify Step**: fresh context, but adds a Step kind, a Session and latency to every Task; deferred behind the §5.6 trigger. **Execute's `receiving-review` only** (today): a wrong finding costs an execute round and still reaches the Note. |
| How lenses run | Named passes in one validate Session | **Parallel lens Steps**: about 7× cost, plus Core work to run Steps in parallel on one Task and merge their verdicts. **Subagents in the Session**: invisible to Core (implementation decisions §2). |
| Who computes diff facts | Development code, in the validate Step's context | **The agent with git**: nondeterministic and skippable, the job is mechanical. **`platform/check`**: the check passes or fails and is this repository's; facts are input for any repository. |
| Architecture rules | import-linter contracts in the check | **More hand-written AST tests**: reinvents a maintained tool. **Prose in `code-standards` only**: an agent's shortest path breaks boundaries a compiler cannot see (research §7.2). |
| Severity | Finding, flag or nothing, as today | **A nit tier**: nits are the noise this Project removes; style is the linter's. |
| Evidence | Required fields per finding | **Confidence scores**: poorly calibrated; evidence can be checked, a probability cannot. |
| Trust in PR comments | Split by originator trust: owner direction versus review items | **Keep one list**: any commenter, or a future bot, speaks with the owner's authority. **Drop non-owner comments**: loses useful input, such as a collaborator's review. |
| Skills now versus after Development Task 11 | This Project names validate's and execute's Skills and thins those two prompts (Task 11's work for these Steps) | **Edit the prompts too**: two homes for one procedure. **Wait for Task 11**: the new behaviour would sit unused in Skills. |
| External review bot | Not now | **Add Claude Code Review or Codex on PRs**: a second model and context is a real hedge, but it costs about $15–25 per review and adds a GitHub-posting actor. Revisit by the §5.6 trigger. Once trust routing lands, its comments arrive as review items with no further design. |

## 7. Dependencies and order constraints

- **Core Session profile** (Core completion Task 1): landed. `SessionSpec.skills` and `STEP_SKILLS` exist.
- **Development roadmap Task 1** (outcome schema with flags, stop and verdict): it overlaps with §5.4. Either goes first, and the second extends the first. They must not define two verdict shapes.
- **Development roadmap Task 8** (merge Note content): it takes §5.5 as the validate report's content.
- **Development roadmap Task 11** (Skills loaded, prompts thin): this Project does that work for validate and execute; Task 11 keeps planning Steps.
- **Standards and Skills foundation Tasks 9–10** (Step Skills `validate` and `execute`): when they land, they call the discipline Skills changed here. Until then, Sessions name the discipline Skills directly.
- **Knowledge, Evals, Ratchet and Learnings:** it consumes §5.6. Its eval runner grades the model-graded part of the cases added here; until then the cases check their deterministic part, as `validate-owner-direction` does.
- **Inside this Project, order matters:**
  - Skills loaded, then the Skill text changes, so they take effect.
  - The outcome schema before the merge Note and the measures.
  - Diff facts before the tests pass relies on them.

## 8. Open questions

Each question has a default the Project plan uses unless the owner says otherwise.

- **Should a `trusted` collaborator's comment carry owner authority?** *Default:* no. Only `internal` (the owner) gives direction, and a trusted collaborator's comments are review items answered on their merits. The owner can widen this later by policy.
- **Revisit thresholds** in §5.6. *Default:* as written, reviewed when the Learnings project builds its measures.
- **Import-linter layers inside Core.** *Default:* start with app independence and Core-independent-of-apps. Add internal layers only where the dependency graph already obeys them, so the contract records a fact rather than forcing a refactor.
