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
  task_title: null,
  ...fields,
});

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
};
