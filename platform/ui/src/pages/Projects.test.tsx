import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { actionsOf, ProjectEditForm, revisionOf } from "./Projects";

const project = { title: "Small fixes", goal: "Fix small things" };

test("the edit form starts from the current title and goal", () => {
  const html = renderToStaticMarkup(
    <ProjectEditForm
      title={project.title}
      goal={project.goal}
      onTitle={() => {}}
      onGoal={() => {}}
      onSave={() => {}}
      onCancel={() => {}}
    />,
  );

  expect(html).toContain('value="Small fixes"');
  expect(html).toContain(">Fix small things</textarea>");
  expect(html).toContain("Save");
  expect(html).toContain("Cancel");
});

test("a revision holds only what changed", () => {
  expect(revisionOf(project, "Renamed", project.goal)).toEqual({ title: "Renamed" });
  expect(revisionOf(project, project.title, "New goal")).toEqual({ goal: "New goal" });
  expect(revisionOf(project, "A", "B")).toEqual({ title: "A", goal: "B" });
});

test("an unchanged or whitespace-only edit is no revision, so cancel-like saves post nothing", () => {
  expect(revisionOf(project, "  Small fixes ", project.goal)).toEqual({});
});

test("a done Project can be edited and raised on but not paused or abandoned; an abandoned one takes nothing", () => {
  expect(actionsOf("active")).toEqual({ edit: true, pause: true, abandon: true });
  expect(actionsOf("done")).toEqual({ edit: true, pause: false, abandon: false });
  expect(actionsOf("abandoned")).toEqual({ edit: false, pause: false, abandon: false });
});
