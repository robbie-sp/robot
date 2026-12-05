import { expect, test } from "vitest";
import type { TaskOut } from "../client";
import { projectLabel, visibleTasks } from "./Tasks";

function task(id: number, project_id: number | null, state = "active"): TaskOut {
  return {
    id,
    project_id,
    app: "development",
    task_type: "build",
    position: project_id === null ? null : 1,
    title: `Task ${id}`,
    description: "",
    state,
    blocked_on: null,
    blocked_reason: null,
    details: [],
    current_step_kind: null,
    current_step_state: null,
  };
}

const TASKS = [task(1, 7), task(2, null), task(3, null, "abandoned")];

test("the Project column says No Project for a Task with none", () => {
  expect(projectLabel(task(1, 7))).toBe("Project 7");
  expect(projectLabel(task(2, null))).toBe("No Project");
});

test("the No Project filter keeps only Tasks with no Project", () => {
  expect(visibleTasks(TASKS, false, true).map((t) => t.id)).toEqual([2]);
  expect(visibleTasks(TASKS, false, false).map((t) => t.id)).toEqual([1, 2]);
});

test("finished Tasks stay hidden under the filter unless asked for", () => {
  expect(visibleTasks(TASKS, true, true).map((t) => t.id)).toEqual([2, 3]);
});
