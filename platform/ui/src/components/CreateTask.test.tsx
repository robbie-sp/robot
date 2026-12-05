import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { AppOut } from "../client";
import { CreateTaskForm, defaultChoice, offeredApps, taskBody } from "./CreateTask";

const APPS: AppOut[] = [
  { name: "development", note_fields: [], front_door: false, task_types: ["build", "project_review"] },
  { name: "noticeboard", note_fields: [], front_door: true, task_types: [] },
  { name: "fitness", note_fields: [], front_door: false, task_types: ["workout"] },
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

test("the body carries the chosen app and type and a trimmed title", () => {
  expect(taskBody("development", "build", "  Fix it ", "Now")).toEqual({
    app: "development",
    task_type: "build",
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
      title="Fix it"
      description="Now"
      error={null}
      busy={false}
      onApp={none}
      onTaskType={none}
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
