import { expect, test } from "vitest";
import type { NoteOut } from "./client";
import { shouldNotify } from "./notify";

function note(id: number, state: NoteOut["state"] = "open"): NoteOut {
  return {
    id,
    app: "development",
    kind: "review",
    priority: "normal",
    raised_by: "manager",
    title: `Note ${id}`,
    body_md: "",
    provenance: {},
    responses: [],
    project_id: null,
    task_id: null,
    request_id: null,
    state,
    answer: null,
    target_project_id: null,
    link: null,
    project_title: null,
    task_title: null,
    why: null,
    exact_action: null,
    envelope: null,
  };
}

test("shouldNotify only new open notes when hidden", () => {
  const next = [note(1), note(2), note(3, "answered")];
  expect(shouldNotify(new Set([1]), next, true).map((n) => n.id)).toEqual([2]);
});

test("shouldNotify is silent while the window is visible", () => {
  expect(shouldNotify(new Set(), [note(1)], false)).toEqual([]);
});
