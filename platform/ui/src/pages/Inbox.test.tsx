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
    body_md: `Body ${id}`,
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
    task_title: null,
    why: null,
    exact_action: null,
    envelope: null,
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

test("at bare inbox a newer Note arriving does not put any Note in the detail pane", () => {
  const before = renderToStaticMarkup(<Inbox notes={[note(1, null)]} id={undefined} />);
  const after = renderToStaticMarkup(<Inbox notes={[note(2, null), note(1, null)]} id={undefined} />);

  for (const html of [before, after]) {
    expect(html).toContain("Select a Note");
    expect(html).not.toContain("Body 1");
    expect(html).not.toContain("Body 2");
  }
});

test("with a Note selected, a newer Note arriving does not change the detail pane", () => {
  const before = renderToStaticMarkup(<Inbox notes={[note(1, null)]} id={1} />);
  const after = renderToStaticMarkup(<Inbox notes={[note(2, null), note(1, null)]} id={1} />);

  for (const html of [before, after]) {
    expect(html).toContain("Body 1");
    expect(html).not.toContain("Body 2");
  }
});

test("cards link to their Note", () => {
  const html = renderToStaticMarkup(<Inbox notes={[note(2, null), note(1, null)]} id={undefined} />);

  expect(html).toContain('href="#/inbox/1"');
  expect(html).toContain('href="#/inbox/2"');
});
