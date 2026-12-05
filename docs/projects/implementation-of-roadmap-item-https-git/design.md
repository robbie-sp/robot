# Implementation of roadmap item: Development app

## Task 1: Shared domain-request vocabulary (apps/shared/)

### Design

**What and why.** A domain request names a need in its own domain's terms, so the app publishing it knows the shared vocabulary but not who answers (platform architecture, Domain requests across apps). That vocabulary must live in one place both publisher and handler read, or each app invents its own wording and the handlers never match. This Task creates that place and nothing that uses it: no Core change, no publisher, no handler. Platform app Task 2 and Migration Task 1 add to it afterwards.

```text
apps/shared/                      NEW (not a Python package, not a workspace member)
├── README.md                     what the directory holds, the rule for adding an entry
├── domain-requests.yaml          the vocabulary: one entry per need
└── tests/test_domain_requests.py checks the file and the rule's mechanical parts
```

`apps/shared/` will later also hold platform-tier Skills; this Task claims only the vocabulary and the directory.

**The vocabulary file.** One YAML file, a list of entries. Each entry:

| Field | Meaning |
|---|---|
| `name` | Snake-case identifier, the need in the past or present state it describes, e.g. `dated_commitment_exists` |
| `meaning` | One or two sentences: what is the case, and what the publisher expects of a handler |
| `payload` | The structured content: field name → `{type, required, meaning}`; types are `text`, `date`, `datetime`, `integer`, `boolean` and `list`; a `list` carries an `items` mapping of the same shape |

Seeded entries:

```mermaid
flowchart LR
    K[kid-admin / fitness<br/>publish] -->|dated_commitment_exists| T((Task engine))
    F[fitness<br/>publishes] -->|week_of_sessions_proposed| T
    T -->|child Task| S[scheduler<br/>handles]
```
(Illustrative; the arrows to apps exist only after Migration Tasks 6 and 7.)

- `dated_commitment_exists`: `title` (text, required), `starts_on` (date, required), `starts_at` (datetime, optional; absent means all day), `ends_at` (datetime, optional), `people` (list of text, optional), `place` (text, optional), `source` (text, optional: where the publisher found it, so the handler can avoid adding it twice), `notes` (text, optional).
- `week_of_sessions_proposed`: `week_starting` (date, required), `sessions` (list, required) of `{title (text), day (date), minutes (integer), notes (text, optional)}`.

**The rule for adding an entry** (in `README.md`, nowhere else; this section links rather than restates):
1. Add it in the pull request of the Task that first publishes or handles it, never speculatively.
2. Name the need in domain terms: not an act (`create_…`, `send_…`, `add_…`) and not an app.
3. Describe only the content a handler needs; no field exists for one particular handler.
4. Change an existing entry only by adding optional fields; a rename or a removed or newly required field is a new entry and the old one is retired once no manifest names it.
5. The change ratchets like an app change (platform architecture, shared capability ratchets like app changes): it is reviewed as shared capability, since it affects several apps.

**Decisions taken here.**
- *YAML data, not typed models.* Platform architecture says every message is a typed model in the monorepo. The type for a domain request belongs to Core's Publish-a-domain-request wiring, which is later work (Platform app Task 2). Until then a data file avoids a Core change and an `apps/shared` import path that import-linter would have to bless. The test validates the file against a model declared in the test, so the shape is enforced from day one. When Core needs typed models, they are generated or loaded from this file; that is for that Task to decide.
- *No loader.* Nothing reads the file yet, so none is written.
- *Payload dates are `date`/`datetime`, not strings*, so a handler can reject malformed input.

**Out of scope.** Manifest keys for publishing and handling, Core routing, scheduler/kid-admin/fitness apps, the platform-tier Skills.

**Flags.** If the owner wants typed Python models now, say so: it adds a package and an import-linter contract.

### Plan

1. **Test first** (`apps/shared/tests/test_domain_requests.py`). Load the YAML and validate against a pydantic model declared in the test (forbid extra keys, known types, `list` has `items`, `required` defaults to false). Failing: the file does not exist. Further tests: names unique and `^[a-z][a-z0-9_]*$`; no name starts with `create`, `send`, `add`, `book`, `schedule` and none contains an app directory name under `apps/` or the words scheduler, kid, fitness; both seeded names are present; every entry has a non-empty `meaning`.
2. **Create `apps/shared/domain-requests.yaml`** with the two seeded entries as above. Tests pass.
3. **Create `apps/shared/README.md`** with what the directory holds and the rule for adding an entry, applying `document-standards`.
4. **Wire the check.** Add `apps/shared/tests` to `testpaths` and `pythonpath` in the root `pyproject.toml`, and `apps/shared/` to the mutmut `also_copy`. Add `apps/shared` to the README layout table row for `apps/` only if the table lists per-directory entries (otherwise adjust the `apps/` row text to mention `apps/shared/`). Update `AGENTS.md` layout comment for `apps/` in the same way.
5. **Run `platform/check`** (as `verification` says) and confirm it passes with the new test collected (`pytest --collect-only apps/shared` shows it).
6. **Deliver** the pull request per `execute`.

### As built

As designed. The README layout row and the `AGENTS.md` comment for `apps/` now mention `apps/shared/`.

## Task 2: Outcome schema: flags, stop and verdict

### Design

**What and why.** Development's outcome schema is mostly built already. The agentic-review Project delivered `Flag` (with `steer`), `Finding`, the validate `verdict` and `ValidateOutcome`, `ReviewOutcome`, and Steer Notes for `steer` flags (`apps/development/development/outcomes.py`, `manager/failures.py`). This Task closes what is left against Development specification §6: *every flag reaches the owner as a Note, and a Project is not validated while a flag is unanswered*, and a stop says what answer is needed and what is done.

Today against §6:

| Need | Today | Gap |
|---|---|---|
| Flags on any Step's outcome | `flags` is declared separately on the execute, validate and review outcomes | Project plan and Task plan outcomes cannot carry one; the field is repeated three times |
| Every flag becomes a Note | Only `steer` flags are raised; a flag "beyond scope" is dropped by the Manager (`steer_flags`) | The non-steer flag is lost |
| Stop | `needs_input` with `question`; the Note shows only the question | Its `summary` ("what has been done so far", per `judgement`) is not shown to the owner |
| Verdict and findings | Built | None |

```mermaid
flowchart LR
  O[Any Step's outcome<br/>DevOutcome: flags] --> M[Manager: StepDone]
  M -->|flag.steer| S[Steer Note<br/>guidance reaches next Step]
  M -->|other flag| I[Info Note: Flag<br/>acknowledge]
  O -->|needs_input| Q[Question Note<br/>question + done so far]
```

**Does Core's outcome reader take the app's schema?** Yes, unchanged. Core calls the app's `parse_outcome`, which returns a `BaseOutcome` subclass (`core/work/sessions/app.py`); Development already returns its own models. This Task adds a subclass and changes nothing under `platform/`, so it does not wait for Core completion.

**Changes.**
- `DevOutcome(BaseOutcome)` in `outcomes.py` holds `flags: list[Flag]`. `ProjectPlanOutcome`, `TaskPlanOutcome`, `ExecuteOutcome`, `ValidateOutcome` and `ReviewOutcome` extend it and drop their own `flags` fields. `StepFlags` (the reader of a stored result) stays.
- The Manager raises a Note for every flag. `failures.steer_flags` becomes `failures.raise_flags`: a `steer` flag raises the existing Steer Note; any other flag raises an Info Note titled `Flag: <subject>` with the same what, why and suggestion, response `acknowledge`, provenance `flag: "beyond"`. The Task carries on either way, as for steer.
- The Question Note for a stop (`steer_note`) shows the outcome's `summary` under **Done so far** above the question.
- The outcome contract in `context.py` shows `flags` for the project-plan and plan kinds, from one shared `FLAGS_SHAPE` replacing the three copies; the base shape says `question` is the one answer needed and `summary` says what is done so far.

**Decisions taken here.**
- *A stop is `needs_input`, not a new object.* Core's `status` and `question` already carry it, and the Manager's reaction exists. A separate `stop` field would duplicate them and need a Core change.
- *Non-steer flags are Info Notes, not Steer Notes.* The owner is not asked to steer, but the flag stays open until acknowledged, which is what "open flag" will mean when Project validate (roadmap Task 8) refuses a Project with one. That refusal is not built here.
- *Verdict and findings are unchanged.* They are the agentic-review Project's; this Task adds tests only if a gap shows.

**Out of scope.** Blocking Project validate on open flags (roadmap Task 8), flag absorption (deferred, platform §7), the Agent Manager, Skill and prompt changes.

**Flags.** None.

### Plan

1. **Test first** (`apps/development/tests/test_outcomes.py`): each of the five outcome models accepts `flags` (plan outcomes fail today); a plan outcome with a malformed flag is rejected; `outcome_model` results are all `DevOutcome` subclasses.
2. **Add `DevOutcome`** and re-base the five models, deleting their own `flags` fields. Tests pass.
3. **Test first** (`tests/manager/test_mgr_notes.py`): replace the "none for a flag merely beyond scope" assertion. A done Step with a steer flag and a non-steer flag leaves one open Steer Note and one open Info Note `Flag: One` with what, why, suggestion and `acknowledge`; the Task still reaches its merge gate. A project-plan Step with a flag also raises its Note. Failing first.
4. **Add the Info flag Note** in `manager/notes.py` (beside `steer_flag_note`, sharing its body text) and rename `steer_flags` to `raise_flags` in `failures.py` and `manager.py`.
5. **Test first** (`test_mgr_notes.py` or `test_mgr_projects.py`): a `needs_input` outcome's Question Note body contains the summary and the question. Then change `steer_note` to take the summary and update its caller.
6. **Contract text** (`context.py`, `tests/test_context.py`): test that the project-plan and plan contracts mention `flags` and that `needs_input` is described as a stop; then add `FLAGS_SHAPE` and use it in the three kinds that have it today.
7. **Check docs**: `rg "steer_flags|flags"` across `context/development/` and `apps/development/skills/judgement`; change only a statement that is now untrue (for example the Manager's "drops" wording, if any).
8. **Run `platform/check`** as `verification` says, then deliver the pull request per `execute`.

### As built

- The Info Note builder is `beyond_flag_note`, sharing `_flag_body` with the Steer Note.
- `FLAGS_SHAPE` is appended to every kind's contract after its own fields, not placed within each.
- The e2e test `test_needs_input_steer_answer` now expects the Question Note body to end with the question, since it also shows **Done so far**.
- No separate project-plan flag test: `raise_flags` runs for every Step before the kind split, and the outcome-model test covers the plan outcomes.


## Task 3: Working documents in Development

### Design

**What and why.** Today each Project's design is one `docs/projects/<slug>/design.md` in the target repository: the plan Step commits it to the Task's branch, execute edits it, and a pull request mixes it with code. Development architecture §5 moves working documents into Development. This Task builds that for the documents the app produces today, and settles what architecture §9 left open: naming, indexing, and how the owner's pi sessions reach Core.

```mermaid
flowchart LR
  P[plan Step] -->|writes $ROBOT_DOCUMENT_DIR/document.md + visuals| D[(Session artifacts dir)]
  P -->|StepDone| X[dev_documents: version staged]
  G[gate accepted] -->|StepAccepted| X2[version accepted]
  X --> X2
  O[owner pi session] -->|POST /api/notes, document: project_design| N[new Project:<br/>design v1 accepted]
  X2 -->|copied read-only to<br/>.working-documents/| S[later Steps]
  X2 --> C[Core: GET /api/projects/id/documents] --> U[Project and Task pages]
  O -->|curl GET| C
```

**Decisions taken here.**

- *Naming.* A document is identified by Project, optional Task, `kind` and an integer `version` counted from 1 within that key. Kinds are `project_design` (Project-level) and `task_plan` (Task-level). Today's plan Step writes the Task's design and plan as one document, so `task_plan` holds both until Task 4 adds a `task_design` kind and narrows `task_plan` to the plan. Kinds are data, so that needs no migration. The document is `document.md`; visuals sit beside it in the same directory.
- *Storage.* A version is a directory in artifacts, so it is backed up with them. A Step's version is its Session's output directory, `artifacts/sessions/<run_id>/document/`, referenced in place and never copied or written again, which is what makes an accepted version fixed. Documents without a Step (imported, captured from the owner) go to `artifacts/documents/<project id>/<kind>[-task-<id>]/v<n>/`. The index stores the path relative to `artifacts/`.
- *Index.* `dev_documents` (id, project_id, task_id, kind, version, state, step_id, path), projected from Facts as the rest of Development's State is. State is `staged`, `accepted` or `superseded`. `StepDone` of a plan Step with a Task creates a staged version and supersedes the earlier staged one; `StepAccepted` accepts it. A Fact `DocumentStored(kind, task_id, path, source)`, declared in Development, creates an accepted version for the two cases without a Step.
- *The owner's pi sessions use Core's client API on localhost.* The broker is scoped to one Step's Session, so it is no use to them. Reading: two new generic routes, `GET /api/projects/{id}/documents` (every version of the Project's documents, with Task id, kind, version, state) and `GET /api/projects/{id}/documents/{doc_id}` (the markdown). Proposing: the existing `POST /api/notes`, whose subject may now carry `document: "project_design"`; the Note's text is then the design, and the Project it starts gets it as design v1, accepted. A new Skill, `working-documents`, gives the commands, and the owner's sessions load it with the rest of Development's Skills (implementation decisions §3).
- *Core stays ignorant of documents.* The routes call an optional runtime protocol, `DocumentSource` (`list_documents`, `read_document`), which Development implements; an app without it answers 404. Core does not learn the kinds or the storage.
- *Imported design is accepted at once.* An owner's captured design has no gate to pass until Task 5 adds one; Task 5 may route it through that gate.
- *Steps read documents from the worktree.* A Session may read only its worktree, so context assembly copies the accepted versions it needs into `<worktree>/.working-documents/`, read-only, and the prompt lists them. The directory is added to the worktree's `info/exclude`, so a Session never commits it. A Step gets the accepted `project_design`; the accepted `task_plan` of every earlier Task in the Project; for a Task's plan Step, its latest staged `task_plan` and the feedback on it; for execute, validate and review, its own accepted `task_plan`.
- *Execute no longer edits the design.* Departures from the design go under a "Departures from the design" heading in the pull request description.
- *Outcome.* A done plan outcome no longer carries `commit_sha` or `section_md`: `parse_outcome` instead requires a non-empty `document.md` in the Step's document directory. `ROBOT_DOCUMENT_DIR` is given to the Session in `SessionSpec.env`; it lies beside the outcome file, which a Session may already write.
- *Closing Task stays.* `project_review` keeps its Steps; only its instruction to delete `docs/projects/<slug>/` goes.

**Import.** The documents must be bundled, because a migration or startup import cannot read a folder this PR removes. The PR adds `apps/development/imports/<slug>.md` for each folder whose slug has a Development Project (`core-completion-sessions-sources-and-sta`, `new-project-robot-small-fixes-dec` and this Project's), and removes those three folders. When Development's Manager is built, an idempotent import stores each as `project_design` v1 through `DocumentStored`, skipping any Project that already has one. The bundle is then dead weight; the Project review Task deletes it. Today's Projects keep working: a Task whose plan was accepted before this lands has no `task_plan` document, so its context points the Step at that Task's section in the Project design instead.

**Pages.** The Project page lists the Project's documents and its Tasks' (kind, Task, version, state) and shows the selected one with the client's existing `react-markdown`; the Task page lists its own. Diffs between versions and diagram rendering are Task 9.

**Left alone.** `agentic-review/` has no Development Project (it was built outside the app), and its design and plan are linked from `context/development/architecture.md`, `context/development/implementation-decisions.md`, `docs/roadmap/README.md` and `docs/roadmap/development-app.md`. Retiring it is a separate Task, not this one: it moves what must last (the review lenses, refutation, ledger, Steer Notes and closing review) into `context/development/` and the Skills, repoints or drops those four links, and deletes the folder, so that nothing links to a design or plan that is deleted. This Task leaves the folder and the links as they are, and the root README `docs/` row becomes "Roadmap, research notes and the Agentic review design" until then. Also out: the Task design and Project design Steps and gates (Tasks 4 and 5), rendered Notes (Task 9), reading a document in a Review Note, and proposing a new version of an existing Project's document from a pi session (it needs the gates of Tasks 4 and 5).

**Flags.** (1) This Task changes `platform/` (client routes, one optional protocol), so its pull request is held at `merge_platform_pr`, and it may touch the same files as Core completion. (2) Following the owner's feedback, the `agentic-review/` folder stays in this Task and a further Task should retire it as above and move its durable review documentation into the Development app; the plan has no such Task, so it needs adding (suggested after this one, before Task 15's Project review, which may otherwise absorb it). (3) The imported `design.md` of this Project holds Tasks 1 to 3's sections, not a design in the later sense; it is kept whole as the record.

### Plan

1. **Index and Fact** (tests first, `apps/development/tests/test_documents.py`). Test: StepDone of a Task plan Step with `document.md` creates version 1 staged; a second supersedes it with version 2; StepAccepted accepts; a Step of another app, a `needs_input` outcome, and a project-plan Step create nothing; `DocumentStored` creates an accepted version, numbering within its key. Then add `DevDocumentRow` and migration `0003_documents` (create `dev_documents`, drop `dev_tasks.plan_commit`), `DocumentStored`, and the projectors; remove the `plan_commit` projection and its tests. Run `migrations-check`.
2. **Outcome** (tests in `test_outcomes.py`, `test_development_steps.py`). `TaskPlanOutcome` drops `commit_sha` and `section_md`. `parse_outcome` rejects a done plan outcome with a missing or empty `document.md`, using the Step's Session `run_id` and the artifacts directory `Development.manager` sets on its Sessions (as it sets `github`). Update the contract text in `context.py`, the plan prompt and `task_plan_done` in `manager/tasks.py`.
3. **Document directory.** `spec` sets `ROBOT_DOCUMENT_DIR` for plan Steps (test: the env value is under the outcome file's directory and the prompt names it).
4. **Context assembly** (tests in `test_context.py`). Replace the design-document path and section extraction with a "Working documents" section that follows the rules above and names the files; copy the files read-only into `.working-documents/` in `spec` and add it to the worktree's `info/exclude` in `prepare_workdir` (test with a real temporary git worktree that `git status` stays clean). Keep `section_heading` for the fallback to a Task's section in the Project design. Remove `design_doc_path` and `design_doc_dir` and their uses in `gates.py` and `projects.py`.
5. **Notes.** The Task plan Review Note shows the staged `task_plan` text read from its file and links to the Task page instead of a commit; the merge Note links the accepted `task_plan` on the Task page instead of a repository path. Update `test_mgr_notes.py`. The `project_review` Task description loses the deletion instruction (`test_mgr_projects.py`).
6. **Owner Note with a design.** `OwnerNoteSubject` gains optional `document: Literal["project_design"]`; `_create_project` writes the text as v1 and appends `DocumentStored` (tests: a Note with it creates the Project with an accepted `project_design`; one without creates none; an unknown value is rejected by `check_owner_note`).
7. **Import** (`development/imports.py`, tests with temporary bundles). Idempotent; skips a slug with no Project; run from `Development.manager`. Add the three bundled files from the folders as they stand, then remove those folders.
8. **Core routes** (`platform/`, tests in `platform/tests/client/test_api.py`). Add `DocumentSource` and its output models to `core/registry/runtime.py`, the two routes to `core/client/app.py`, and regenerate the OpenAPI types for the UI. Development implements `list_documents` and `read_document`, refusing a document that belongs to another Project (404).
9. **Pages** (`platform/ui`, a component test beside `Details.test.tsx`). A `Documents` component on the Project and Task pages: list, select, render markdown.
10. **The Skill and the other Skills.** Add `apps/development/skills/working-documents/SKILL.md` (read and propose with `curl` against `http://localhost:<port>/api`, the port from `~/.config/robot/config.toml` or 8765). Edit `task-design-plan`, `task-design`, `project-design-plan` (if it names the file), `execute` (read the document; departures in the PR), `cleanup` (read the accepted documents from `.working-documents/`; no deletion), and `pull-request` (a departures heading) wherever they name the repository file, found by `rg "design document|design\.md|As built|docs/projects"` under `apps/development/`. Run the Skill layout test; give the new Skill the description rules in `skill-writing`.
11. **E2E.** Change the fake agent in `platform/tests/e2e/` (`test_project_flow.py`, `test_paths.py`) to write `document.md` in `$ROBOT_DOCUMENT_DIR` instead of committing `DOC`; the flow still reaches the gate, and the version is accepted afterwards.
12. **Long-lived documents.** Record naming, storage, indexing and the owner's route in `context/development/implementation-decisions.md` and drop them from architecture §9; fix the stale statements found by `rg "design.md|docs/projects|working document"` in `context/` (platform architecture §24 included); change the root README `docs/` row; tick the working-documents item in `docs/roadmap/development-app.md` only if that file keeps a status. Add the `working-documents` Skill to the architecture §4 table.
13. **Check and deliver.** Run `platform/check` as `verification` says, then deliver the pull request per `execute`, naming the Task's `merge_platform_pr` hold and the departures from this design.
