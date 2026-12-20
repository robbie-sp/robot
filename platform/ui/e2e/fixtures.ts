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
  task_title: null,
  ...fields,
});

const wideHeader = Array.from({ length: 10 }, (_, i) => `Column ${i + 1}`);
const wideRows = Array.from({ length: 30 }, (_, r) =>
  Array.from({ length: 10 }, (_, c) => `row_${r + 1}_column_${c + 1}_an_unbroken_identifier_that_keeps_the_column_wide`),
);
/** A table of ten columns with long cells and thirty rows: wider and taller than the viewport. */
const wideTable = [wideHeader, wideHeader.map(() => "---"), ...wideRows].map((row) => `| ${row.join(" | ")} |`).join("\n");
/** A flowchart of twenty-five chained nodes: wider than the viewport. */
const largeDiagram = `flowchart LR\n${Array.from({ length: 24 }, (_, i) => `  N${i}["Step number ${i + 1} of the long chain"] --> N${i + 1}["Step number ${i + 2} of the long chain"]`).join("\n")}`;

const filler = Array.from({ length: 4 }, (_, i) => `Paragraph ${i + 1}. ${"A design is read at a gate, so it should read like a document. ".repeat(8)}`).join("\n\n");

/** A design document: a table, task list, strikethrough, code, a diagram, nested headings, a repo link. */
export const design = `# Reading designs in the client

A design is read at a gate, so it should read like a document: see context/specification.md for the domain language, or https://example.com for a bare link.

## Overview

${filler}

## Background

${filler}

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

A diagram that does not parse:

\`\`\`mermaid
flowchart LR
  A -->
\`\`\`

### Wide table

${wideTable}

### Large diagram

\`\`\`mermaid
${largeDiagram}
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

## The \`run\` step

${filler}

## Overview

${filler}

## Consequences

${filler}

## Rollout

${filler}

<script>alert(1)</script>
`;

const flag = note({
  id: 4,
  title: "Flag: Repository URL and ref for relative repo links are not decided (open question 1).",
  kind: "info",
  priority: "low",
  task_id: 2,
  task_title: "Shared markdown component",
  body_md:
    "Raised by the Task's design Step.\n\n" +
    "Repository URL and ref for relative repo links are not decided (open question 1).\n\n" +
    "**Why it matters**\n\nCore must supply them; the Project design does not say where from.\n\n" +
    "**Suggestion**\n\nTake the URL from the repo's git remote in Core.\n\n" +
    "**Accept suggestion** asks a Project plan Step to act on the suggestion. " +
    "**Reply** sends it your own answer instead. **Dismiss** closes the flag and changes nothing.",
  provenance: { project_id: "1", task_id: "2", step_id: "5", flag: "beyond" },
  responses: [
    { id: "accept", label: "Accept suggestion", takes_text: false, approves: false, request: null },
    { id: "respond", label: "Reply", takes_text: true, approves: false, request: null },
    { id: "dismiss", label: "Dismiss", takes_text: false, approves: false, request: null },
  ],
});

const notes: NoteOut[] = [
  flag,
  note({ id: 5, title: "Review the reading design", body_md: design }),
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
    front_door: false,
    name: "development",
    note_fields: [],
    task_types: ["build", "project_review"],
    tasks_need_project: true,
  },
  {
    front_door: true,
    name: "noticeboard",
    note_fields: [{ name: "repo", label: "Repository", choices: ["robbie-sp/robot"] }],
    task_types: [],
    tasks_need_project: false,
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
