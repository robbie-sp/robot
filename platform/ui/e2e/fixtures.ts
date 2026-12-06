import type { AppOut, HealthOut, NoteOut, ProjectOut } from "../src/client";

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

const notes: NoteOut[] = [
  note({ id: 3, title: "Approve the merge of Task 3", kind: "decide", priority: "high" }),
  note({ id: 2, title: "Review the design of Task 4" }),
  note({ id: 1, title: "Task 2 merged", kind: "info", state: "open" }),
];

const projects: ProjectOut[] = [
  {
    app: "development",
    details: [{ label: "Branch", value: "dev/standards-and-skill-foundation" }],
    goal: "Land the written process so every session follows one process.",
    id: 1,
    last_activity_at: "2025-01-01T09:00:00Z",
    state: "active",
    title: "Standards and Skills foundation",
  },
];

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
};
