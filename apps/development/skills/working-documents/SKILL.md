---
name: working-documents
description: How to read and propose Development's working documents (a Project's design, a Task's plan) through Core's local API, from a Step's worktree or from the owner's own pi session. Load when you need a design or plan, or when the owner asks to capture a design as a new Project.
---

Working documents live in Development, not in the target repository. Each is a series of versions (`project_design` for a Project, `task_plan` for a Task) that is `staged`, `accepted` or `superseded`. Never commit one.

**In a Step.** Read the accepted versions the context lists, read-only, under `.working-documents/` in your worktree. A Task design or plan Step writes its own document to `$ROBOT_DOCUMENT_DIR/document.md`, visuals as diagrams in it; the system stores its text as the next version in the database.

**From the owner's session.** Core listens on localhost; the port is `port` in `~/.config/robot/config.toml`, else 8765. Do not use the broker socket: it belongs to one Step.

- Read the versions of a Project's documents: `curl -s http://localhost:8765/api/projects/<project id>/documents`. Each has an `id`, a `task_id` (null for the Project's own), a `kind`, a `version` and a `state`.
- Read one as markdown: `curl -s http://localhost:8765/api/projects/<project id>/documents/<id>`. A 404 means the id is not that Project's.
- Propose a design as a new Project: post a Note whose `subject` carries the repository and `"document": "project_design"`. The Note's text is the design; the Project it starts has it as design v1, staged, for the Project's design Step to check and offer for acceptance.

```
curl -s -X POST http://localhost:8765/api/notes \
  -H 'Content-Type: application/json' \
  -d '{"text": "<title line>\n\n<the design in markdown>", "subject": {"repo": "owner/name", "document": "project_design"}}'
```

The first line of the text becomes the Project's title. Proposing a new version of an existing document is not available yet.
