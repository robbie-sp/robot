import type { AppOut, DocumentOut, HealthOut, NoteOut, ProjectDetailOut, ProjectOut } from "../src/client";

const note = (fields: Partial<NoteOut> & Pick<NoteOut, "id" | "title">): NoteOut => ({
  answer: null,
  app: "development",
  body_md: "",
  kind: "review",
  link: null,
  priority: "normal",
  project_id: 1,
  project_title: "Standards and Skills foundation",
  provenance: {},
  raised_by: "development",
  request_id: null,
  responses: [],
  state: "open",
  target_project_id: null,
  task_id: null,
  ...fields,
});

/** A design document: a table, task list, strikethrough, code, a diagram, nested headings, a repo link. */
export const design = `# Reading designs in the client

A design is read at a gate, so it should read like a document: see context/specification.md for the domain language, or https://example.com for a bare link.

## Options

| Option | Cost | Verdict |
|--------|------|---------|
| Plain markdown | low | ~~keep~~ |
| Shared component | medium | pick |

- [x] choose the library
- [ ] add highlighting
- ~~old idea~~

[The specification](context/specification.md)

### Flow

\`\`\`mermaid
flowchart LR
  Core --> Client
  Client --> Owner
\`\`\`

### Code

\`\`\`python
def render(text: str) -> str:
    return text.strip()
\`\`\`

\`\`\`typescript
export function render(text: string): string {
  return text.trim();
}
\`\`\`

<script>alert(1)</script>
`;

const notes: NoteOut[] = [
  note({ id: 4, title: "Review the reading design", body_md: design }),
  note({ id: 3, title: "Approve the merge of Task 3", kind: "decide", priority: "high" }),
  note({ id: 2, title: "Review the design of Task 4" }),
  note({ id: 1, title: "Task 2 merged", kind: "info", state: "open" }),
];

const project: ProjectOut = {
  app: "development",
  details: [{ label: "Branch", value: "dev/standards-and-skill-foundation" }],
  goal: "Land the written process so every session follows one process.",
  id: 1,
  last_activity_at: "2025-01-01T09:00:00Z",
  state: "active",
  title: "Standards and Skills foundation",
};
const projects: ProjectOut[] = [project];

const documents: DocumentOut[] = [
  { id: 10, task_id: null, kind: "project_design", version: 1, state: "accepted" },
];

const projectDetail: ProjectDetailOut = { ...project, tasks: [], plan_steps: [] };

const health: HealthOut = {
  draining: false,
  sessions: [],
  max_sessions: 2,
  queued: [],
  stopped: {},
  sweep: { failing_since: null, last_error: null, last_error_at: null, last_ok_at: null },
};

const apps: AppOut[] = [
  {
    front_door: true,
    name: "noticeboard",
    note_fields: [{ name: "repo", label: "Repository", choices: ["robbie-sp/robot"] }],
    task_types: [],
  },
];

/** Answers to the UI's reads, keyed by path and query. */
export const fixtures: Record<string, unknown> = {
  "/api/apps": apps,
  "/api/notes?state=all": notes,
  "/api/health": health,
  "/api/projects": projects,
  "/api/projects/1": projectDetail,
  "/api/projects/1/documents": documents,
  "/api/projects/1/documents/10": design,
  "/api/repository": { url: "https://github.com/robbie-sp/robot", ref: "main" },
};
