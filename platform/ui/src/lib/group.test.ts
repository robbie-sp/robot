import { expect, test } from "vitest";
import type { NoteOut } from "../client";
import { groupNotes } from "./group";

function note(id: number, kind: NoteOut["kind"], overrides: Partial<NoteOut> = {}): NoteOut {
  return {
    id,
    app: "development",
    kind,
    priority: "normal",
    raised_by: kind === null ? "owner" : "manager",
    title: `Note ${id}`,
    body_md: "",
    provenance: {},
    responses: [],
    project_id: null,
    task_id: null,
    request_id: null,
    state: "open",
    answer: null,
    target_project_id: null,
    link: null,
    project_title: null,
    task_title: null,
    why: null,
    exact_action: null,
    envelope: null,
    ...overrides,
  };
}

test("groupNotes splits and orders", () => {
  const g = groupNotes([note(1, "info"), note(2, "review"), note(3, "decide")]);
  expect(g.needsYou.map((x) => x.id)).toEqual([3, 2]);
  expect(g.forInformation.map((x) => x.id)).toEqual([1]);
});

test("groupNotes puts question in needs you and orders information newest first", () => {
  const g = groupNotes([note(1, "info"), note(4, "question"), note(5, "info")]);
  expect(g.needsYou.map((x) => x.id)).toEqual([4]);
  expect(g.forInformation.map((x) => x.id)).toEqual([5, 1]);
});

test("groupNotes excludes owner notes", () => {
  const g = groupNotes([note(1, null), note(2, "review")]);
  expect(g.needsYou.map((x) => x.id)).toEqual([2]);
  expect(g.forInformation).toEqual([]);
});
