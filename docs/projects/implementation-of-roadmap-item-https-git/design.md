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
