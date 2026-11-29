import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { NoteOut } from "../client";
import { Inbox } from "./Inbox";

function note(id: number, project_title: string | null): NoteOut {
  return {
    id,
    app: "development",
    kind: "info",
    priority: "normal",
    raised_by: "manager:development",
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
    project_title,
  };
}

test("a card shows the title of the Project its Note relates to", () => {
  const html = renderToStaticMarkup(<Inbox notes={[note(1, "Small fixes")]} id={undefined} />);

  expect(html).toContain('<span class="tag proj" title="Small fixes">Small fixes</span>');
});

test("a card for a Note with no Project shows no Project chip", () => {
  const html = renderToStaticMarkup(<Inbox notes={[note(1, null)]} id={undefined} />);

  expect(html).not.toContain("tag proj");
});
