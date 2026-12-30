import { expect, test } from "vitest";
import { describeView, type FeedbackContext, formatContext, selectionText } from "./feedback";

const ENV = { at: "2025-01-01T12:00:00.000Z", viewport: "1280×800", selection: null };

const FULL: FeedbackContext = {
  hash: "#/tasks/7",
  page: "tasks",
  project: { id: 3, title: "Random fixes", state: "active" },
  task: { id: 7, title: "Button", state: "active" },
  step: { id: 9, kind: "design", state: "running" },
  note: null,
  at: ENV.at,
  viewport: ENV.viewport,
  selection: "a\n\"b\"",
};

const BARE: FeedbackContext = { ...FULL, hash: "#/inbox", page: "inbox", project: null, task: null, step: null, selection: null };

test("the block lists the screen, entities, time and selection in order", () => {
  expect(formatContext(FULL).split("\n")).toEqual([
    "---",
    "Feedback context (sent from the client)",
    "- Screen: `#/tasks/7` (tasks)",
    '- Project: 3 "Random fixes" (active)',
    '- Task: 7 "Button" (active)',
    "- Step: 9 design, running",
    "- Sent: 2025-01-01T12:00:00.000Z · window 1280×800",
    '- Selected text: "a \\"b\\""',
  ]);
});

test("absent entities leave their lines out", () => {
  expect(formatContext(BARE).split("\n")).toEqual([
    "---",
    "Feedback context (sent from the client)",
    "- Screen: `#/inbox` (inbox)",
    "- Sent: 2025-01-01T12:00:00.000Z · window 1280×800",
  ]);
});

test("a selection of a rule stays on one quoted line", () => {
  const block = formatContext({ ...BARE, selection: "---\n# Heading" });
  expect(block.split("\n").at(-1)).toBe('- Selected text: "--- # Heading"');
});

function stub(responses: Record<string, unknown>) {
  const calls: string[] = [];
  const get = <T,>(path: string): Promise<T> => {
    calls.push(path);
    return path in responses ? Promise.resolve(responses[path] as T) : Promise.reject(new Error("gone"));
  };
  return { get, calls };
}

const PROJECT = { id: 3, title: "P", state: "active" };

test("a Task page reads the Task, its latest Step and its Project", async () => {
  const { get, calls } = stub({
    "/api/tasks/7": { id: 7, title: "T", state: "active", project_id: 3, steps: [{ id: 1, kind: "plan", state: "done" }, { id: 2, kind: "execute", state: "running" }] },
    "/api/projects/3": PROJECT,
  });
  const ctx = await describeView({ page: "tasks", id: 7 }, "#/tasks/7", get, ENV);
  expect(calls).toEqual(["/api/tasks/7", "/api/projects/3"]);
  expect(ctx.task).toEqual({ id: 7, title: "T", state: "active" });
  expect(ctx.step).toEqual({ id: 2, kind: "execute", state: "running" });
  expect(ctx.project).toEqual(PROJECT);
});

test("a Project page makes one GET", async () => {
  const { get, calls } = stub({ "/api/projects/3": PROJECT });
  const ctx = await describeView({ page: "projects", id: 3 }, "#/projects/3", get, ENV);
  expect(calls).toEqual(["/api/projects/3"]);
  expect(ctx.project).toEqual(PROJECT);
});

test("a Note page reads the Note and its Project; the list pages read nothing", async () => {
  const { get, calls } = stub({ "/api/notes/5": { id: 5, title: "N", project_id: null, target_project_id: 3 }, "/api/projects/3": PROJECT });
  const ctx = await describeView({ page: "inbox", id: 5 }, "#/inbox/5", get, ENV);
  expect(calls).toEqual(["/api/notes/5", "/api/projects/3"]);
  expect(ctx.note).toEqual({ id: 5, title: "N" });
  const none = stub({});
  await describeView({ page: "inbox", id: undefined }, "#/inbox", none.get, ENV);
  expect(none.calls).toEqual([]);
});

test("a failing Project GET leaves it null; a Task of no Project makes none", async () => {
  const task = { id: 7, title: "T", state: "active", project_id: 3, steps: [] };
  const failing = await describeView({ page: "tasks", id: 7 }, "#/tasks/7", stub({ "/api/tasks/7": task }).get, ENV);
  expect(failing.project).toBeNull();
  expect(failing.task?.id).toBe(7);
  const orphan = stub({ "/api/tasks/7": { ...task, project_id: null } });
  await describeView({ page: "tasks", id: 7 }, "#/tasks/7", orphan.get, ENV);
  expect(orphan.calls).toEqual(["/api/tasks/7"]);
});

test("a selection is cut at 500 characters; a blank one is null", () => {
  const cut = selectionText("x".repeat(600));
  expect(cut).toHaveLength(500);
  expect(cut?.endsWith("…")).toBe(true);
  expect(selectionText("  \n ")).toBeNull();
});
