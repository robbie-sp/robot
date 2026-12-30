import type { NoteOut, ProjectDetailOut, TaskDetailOut } from "../client";
import type { Route } from "./route";

export interface FeedbackContext {
  hash: string;
  page: Route["page"];
  project: { id: number; title: string; state: string } | null;
  task: { id: number; title: string; state: string } | null;
  step: { id: number; kind: string; state: string } | null;
  note: { id: number; title: string } | null;
  at: string;
  viewport: string;
  selection: string | null;
}

type Get = <T>(path: string) => Promise<T>;

const MAX_SELECTION = 500;

/** The owner's selected text, trimmed and cut at 500 characters; null when blank. */
export function selectionText(raw: string): string | null {
  const text = raw.trim();
  if (text === "") return null;
  return text.length > MAX_SELECTION ? `${text.slice(0, MAX_SELECTION - 1)}…` : text;
}

async function orNull<T>(request: Promise<T>): Promise<T | null> {
  try {
    return await request;
  } catch {
    return null;
  }
}

/** What the route shows, read from the API; a GET that fails leaves its entity null. */
export async function describeView(
  route: Route,
  hash: string,
  get: Get,
  env: { at: string; viewport: string; selection: string | null },
): Promise<FeedbackContext> {
  const context: FeedbackContext = {
    hash,
    page: route.page,
    project: null,
    task: null,
    step: null,
    note: null,
    ...env,
  };
  let projectId: number | null = null;
  if (route.id !== undefined && !Number.isNaN(route.id)) {
    if (route.page === "projects") {
      projectId = route.id;
    } else if (route.page === "tasks") {
      const task = await orNull(get<TaskDetailOut>(`/api/tasks/${route.id}`));
      if (task !== null) {
        context.task = { id: task.id, title: task.title, state: task.state };
        const step = task.steps[task.steps.length - 1];
        if (step !== undefined) context.step = { id: step.id, kind: step.kind, state: step.state };
        projectId = task.project_id;
      }
    } else {
      const note = await orNull(get<NoteOut>(`/api/notes/${route.id}`));
      if (note !== null) {
        context.note = { id: note.id, title: note.title };
        projectId = note.project_id ?? note.target_project_id;
      }
    }
  }
  if (projectId !== null) {
    const project = await orNull(get<ProjectDetailOut>(`/api/projects/${projectId}`));
    if (project !== null) context.project = { id: project.id, title: project.title, state: project.state };
  }
  return context;
}

/** The Markdown block appended to the Note body; the selection is quoted on one line. */
export function formatContext(ctx: FeedbackContext): string {
  const lines = ["---", "Feedback context (sent from the client)", `- Screen: \`${ctx.hash}\` (${ctx.page})`];
  if (ctx.project) lines.push(`- Project: ${ctx.project.id} "${ctx.project.title}" (${ctx.project.state})`);
  if (ctx.task) lines.push(`- Task: ${ctx.task.id} "${ctx.task.title}" (${ctx.task.state})`);
  if (ctx.note) lines.push(`- Note: ${ctx.note.id} "${ctx.note.title}"`);
  if (ctx.step) lines.push(`- Step: ${ctx.step.id} ${ctx.step.kind}, ${ctx.step.state}`);
  lines.push(`- Sent: ${ctx.at} · window ${ctx.viewport}`);
  if (ctx.selection !== null) {
    const one = ctx.selection.replace(/\s+/g, " ").replace(/\\/g, "\\\\").replace(/"/g, '\\"');
    lines.push(`- Selected text: "${one}"`);
  }
  return lines.join("\n");
}
