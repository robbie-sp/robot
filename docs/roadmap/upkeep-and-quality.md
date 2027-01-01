# Upkeep and quality

## Outcome

A repository Development works on stays healthy without the owner having to notice what is wrong with it. Findings that no Project needs get built, and the repository as a whole is read for what single changes cannot show.

```mermaid
flowchart TD
  S["Owner, or a schedule"] --> C["Run the programs that report duplication,<br/>dead code and often-changed files"]
  L["Upkeep findings list"] --> C
  C --> R["Reviewers read the whole repository"]
  R --> F["Disprove what they report"]
  F -->|"gate: the owner keeps or rejects each finding"| P["Project plan"]
  P --> T["Tasks"] --> V["Project review of what they changed"] --> X(("Done"))
```

A health review is an ordinary Project: one review of the whole repository, and the Tasks that fix what it finds. Each scheduled run is a new Project, whether or not an earlier one has finished.

## How a review starts

```mermaid
flowchart LR
  W["Weekly schedule Trigger"] --> N{"10 or more PRs merged<br/>since the last review started?"}
  N -->|no| X["Nothing; the count carries<br/>to next week"]
  N -->|yes| R["New health review Project"]
  O["Owner asks"] --> R
```

- **On a schedule:** once a week, Development checks each repository it reviews, and opens a review only if enough has merged. The owner changes the number.
- **On request:** the owner starts one at any time, whatever the count.
- **No approval to start:** a review changes nothing, so the owner's first gate is on its findings.

## How a review works

A health review uses the review Step that the Project review runs ([`giving-review`](../../apps/development/skills/giving-review/SKILL.md) holds the procedure). A Session that changes nothing runs separate reviewers, called lenses, each looking for one kind of problem. It tries to disprove what they report and recommends what is left. The owner approves, and each recommendation becomes a Task.

What differs:

| | Project review | Health review |
|---|---|---|
| **When** | After a Project's Tasks are done | Before the Project has any Task: its findings become the Tasks |
| **Reads** | What the Project changed | The whole repository, changed or not |
| **Judged against** | The Project design | The repository's standards and documents |

The lenses are the Project review's, without the one that checks the design was followed, and one more:

- **Existing:** correctness, tests, security, architecture, code quality and documents, Skills that disagree with each other or with their cases included.
- **Improvement, to be written:** what is hard to change, what can be deleted or simplified, and which Skills, tooling or checks are slow or unreliable.

Before the lenses read, the Session runs programs whose output needs no judgement: `platform/check deep` for duplicated and unused code, the git history for large files that change often and files that change together, and the time the check takes. The lenses start from these and from the upkeep findings list.

## Scope

**In:**
- **Health review**, as above, on one repository. Each finding carries its evidence and files. Every finding the owner keeps is fixed in that review's Project.
- **One list of upkeep findings** in the repository's roadmap ([this repository's](upkeep-findings.md)). It collates what no brief or gap table holds, and every run reads it.
  - A Task deletes the item it implements, in its own pull request.
  - One Task per run deletes the rejected items.
  - The accepted review of a run keeps each rejection and its reason, which later runs read.

**Out** (with the project that owns each item):
- Eval cases with their Skill, and their runner: [Knowledge, Evals, Ratchet and Learnings](knowledge-evals-ratchet-learnings.md) Task 1 holds them, including that they are built in this Project.
- Stalled Tasks, unanswered flags and silent Projects: Monitoring, in [Operations](operations.md).
- Finding improvements from experience (Facts, failures, corrections): the Learnings app, in [Knowledge, Evals, Ratchet and Learnings](knowledge-evals-ratchet-learnings.md). This project builds a finding wherever it came from.
- A brief's own Tasks: its Project. A health review takes findings, and starts no brief's work.

## Depends on

- The list is only as complete as what reaches a repository's roadmap ([`judgement`](../../apps/development/skills/judgement/SKILL.md) says what does).

## Can run in parallel with

- Every other project. It adds no gate.

## Proposed Tasks

Each one pull request, in order.

1. **A review by hand.** The owner runs one review of the whole repository in an Open Session and captures what it finds as a new Project. No code. It settles what counts as a finding, and shows how much one review reads, costs and finds.
2. **The health review.** A Project can open with a review of the whole repository, and the owner keeps or rejects each recommendation. Today a review Step starts only once a Project has a done Task, and reads that Project's changes. With its Skill guidance and cases. Needs Task 1.
3. **Improvement lens.** The lens and the programs it starts from, with its cases. Needs Task 2.
4. **Starting a review.** The weekly Trigger with its count of merged PRs, and the owner's request. Triggers cannot do this today: they create a Task or start a Step, with no such condition, and Development refuses a Task with no Project. Needs Task 2.

## Done when

- A week with fewer than 10 merged PRs since the last review opens none, and a week with 10 or more opens exactly one.
- A health review started by its Trigger reads the whole repository and reaches the owner as one review. Each kept finding becomes a Task of that Project.
- After a run, the list holds no item that was implemented or rejected, and a later run raises neither a rejected finding without new evidence nor one an open run already holds.
- A review with nothing to build or record completes without a Task.

## Risks and open questions

- **Cadence and count.** Weekly and 10 are starting values, revisited after the trial. A busy repository passes 10 every week, so there the schedule alone sets the pace.
- **Noise.** Low-value findings cost the owner attention. Mitigation: evidence on every finding, disproving before reporting, and the trial (Task 1) setting the bar.
- **Owner review cost.** Each Task passes its design, plan and merge gates, there is no lighter task type, and nothing limits how many findings a review raises. Mitigation: the owner rejects findings, and small findings that share a cause are one Task.
- **Too much to read.** A whole repository does not fit one reviewer's context. Mitigation: the review Step splits the reading among its reviewers, and the trial measures the cost.
- **Churn.** A review may refactor for its own sake, or redo an earlier review's work. Mitigation: a finding names the harm it removes or the gain it brings, and rejections carry forward.
- **Rank.** A new Project takes the bottom rank, so a review waits behind other work until the owner moves it.
- **Overlapping runs.** A run may start while an earlier one still has Tasks open. Mitigation: it reads that run's findings first.
- **Two finders.** Learnings and a health review may file the same finding. Mitigation: both read the list first.
