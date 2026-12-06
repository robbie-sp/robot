import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { NoteOut } from "../client";
import { NoteDetail } from "./NoteDetail";

const note: NoteOut = {
  id: 1,
  app: "development",
  kind: "info",
  priority: "low",
  raised_by: "manager:development",
  title: "Flag: Repo links lack a ref.",
  body_md: "Body",
  provenance: {},
  responses: [],
  project_id: 7,
  task_id: 9,
  request_id: null,
  state: "open",
  answer: null,
  target_project_id: null,
  link: null,
  project_title: "Document reader in app",
  task_title: "Shared markdown component",
};

test("a Note names the Project and Task it relates to by title", () => {
  const html = renderToStaticMarkup(<NoteDetail note={note} />);

  expect(html).toContain('<a class="ext" href="#/projects/7">Project: Document reader in app</a>');
  expect(html).toContain('<a class="ext" href="#/tasks/9">Task: Shared markdown component</a>');
});
