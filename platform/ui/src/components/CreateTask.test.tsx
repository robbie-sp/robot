import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { AppOut, ProjectOut } from "../client";
import { CreateTaskForm, defaultChoice, defaultProject, offeredApps, projectsOf, taskBody } from "./CreateTask";

const APPS: AppOut[] = [
  {
    name: "development",
    note_fields: [],
    front_door: false,
    task_types: ["build", "project_review"],
    tasks_need_project: true,
  },
  { name: "noticeboard", note_fields: [], front_door: true, task_types: [], tasks_need_project: false },
  { name: "fitness", note_fields: [], front_door: false, task_types: ["workout"], tasks_need_project: false },
];

const project = (id: number, app: string, state = "active"): ProjectOut => ({
  id,
  app,
  state,
  title: `Project ${id}`,
  goal: "",
  last_activity_at: "2025-01-01T09:00:00Z",
  paused: false,
  rank: null,
  details: [],
});

const PROJECTS = [
  project(1, "development"),
  project(2, "development", "done"),
  project(3, "development"),
  project(4, "fitness"),
  project(5, "development", "abandoned"),
];

test("only apps with task types are offered", () => {
  expect(offeredApps(APPS).map((a) => a.name)).toEqual(["development", "fitness"]);
});

test("the app defaults from the Note's app, else the first offered app", () => {
  expect(defaultChoice(APPS, "fitness")).toEqual({ app: "fitness", taskType: "workout" });
  expect(defaultChoice(APPS, "noticeboard")).toEqual({ app: "development", taskType: "build" });
  expect(defaultChoice(APPS)).toEqual({ app: "development", taskType: "build" });
  expect(defaultChoice([])).toEqual({ app: "", taskType: "" });
});

test("a Task can join only the app's active and done Projects", () => {
  expect(projectsOf(PROJECTS, "development").map((p) => p.id)).toEqual([1, 2, 3]);
});

test("the Project defaults to the Note's, else none, else the first when the app needs one", () => {
  const choices = projectsOf(PROJECTS, "development").filter((p) => p.state === "active");
  expect(defaultProject(choices, true, 3)).toBe(3);
  expect(defaultProject(choices, false, 3)).toBe(3);
  expect(defaultProject(choices, true, 4)).toBe(1);
  expect(defaultProject(choices, true)).toBe(1);
  expect(defaultProject(choices, false)).toBeNull();
  expect(defaultProject([], true)).toBeNull();
});

test("the body carries the chosen app, type and Project and a trimmed title", () => {
  expect(taskBody("development", "build", 3, "  Fix it ", "Now")).toEqual({
    app: "development",
    task_type: "build",
    project_id: 3,
    title: "Fix it",
    description: "Now",
  });
});

function form(props: Partial<Parameters<typeof CreateTaskForm>[0]> = {}) {
  const none = () => undefined;
  return renderToStaticMarkup(
    <CreateTaskForm
      apps={APPS}
      app="development"
      taskType="build"
      projects={projectsOf(PROJECTS, "development")}
      needsProject={true}
      projectId={3}
      title="Fix it"
      description="Now"
      error={null}
      busy={false}
      onApp={none}
      onTaskType={none}
      onProject={none}
      onTitle={none}
      onDescription={none}
      onCreate={none}
      onClose={none}
      {...props}
    />,
  );
}

test("the form lists offered apps and the chosen app's types, filled from the seed", () => {
  const html = form();
  expect(html).toContain("<option>fitness</option>");
  expect(html).not.toContain("noticeboard");
  expect(html).toContain("<option>project_review</option>");
  expect(html).not.toContain("workout");
  expect(html).toContain('value="Fix it"');
});

test("the form shows an API error, and cannot create without a title", () => {
  expect(form({ error: "no such type" })).toContain('<div class="err">no such type</div>');
  expect(form({ title: "  " })).toMatch(/<button class="btn p" disabled="">Create/);
  expect(form()).not.toMatch(/disabled="">Create/);
});

test("the form offers the app's Projects with the chosen one selected", () => {
  const html = form();
  expect(html).toContain('<option value="1">Project: Project 1</option>');
  expect(html).toContain('<option value="3" selected="">Project: Project 3</option>');
  expect(html).not.toContain("Project 4");
});

test("the form offers no Project only to an app that allows it", () => {
  expect(form()).not.toContain("No Project");
  expect(form({ needsProject: false, projectId: null })).toContain('<option value="" selected="">No Project</option>');
});

test("the form cannot create without a Project when the app needs one", () => {
  expect(form({ projects: [], projectId: null })).toMatch(/<button class="btn p" disabled="">Create/);
  expect(form({ needsProject: false, projectId: null })).not.toMatch(/disabled="">Create/);
});
