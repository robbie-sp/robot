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
  why: null,
  exact_action: null,
  envelope: null,
};

test("a Note names the Project and Task it relates to by title", () => {
  const html = renderToStaticMarkup(<NoteDetail note={note} />);

  expect(html).toContain('<a class="ext" href="#/projects/7">Project: Document reader in app</a>');
  expect(html).toContain('<a class="ext" href="#/tasks/9">Task: Shared markdown component</a>');
});

const withEnvelope: NoteOut = {
  ...note,
  kind: "decide",
  why: "A Session asked for something held.",
  exact_action: "**TaskCreateRequested**: Do it",
  responses: [
    { id: "approve_once", label: "Approve once", takes_text: false, approves: true, request: null, starts: "runs the held request once" },
    { id: "decline", label: "Decline", takes_text: false, approves: false, request: null, starts: "refuses it" },
  ],
  envelope: {
    project: { id: 7, name: "Messages", url: "#/projects/7" },
    task: { id: 9, name: "Envelope (#9)", url: "#/tasks/9" },
    step: { id: 3, kind: "validate" },
    stages: ["design", "plan", "execute", "validate"],
    stage: "validate",
    purpose: "Give every Note a template.",
    links: [{ label: "Diff", url: "https://example.test/files" }],
  },
};

test("a Note with an envelope shows the header, the why line, the exact action and what each button starts", () => {
  const html = renderToStaticMarkup(<NoteDetail note={withEnvelope} />);

  expect(html).toContain("Envelope (#9)");
  expect(html).toContain("[validate]");
  expect(html).toContain("Give every Note a template.");
  expect(html).toContain("https://example.test/files");
  expect(html).toContain("Why you are seeing this:");
  expect(html).toContain("A Session asked for something held.");
  expect(html).toContain("Exact action");
  expect(html).toContain("TaskCreateRequested");
  expect(html).toContain("starts: runs the held request once");
  expect(html).not.toContain("Project: Document reader in app");
});

test("each line the exact action quotes is marked off from the Note's own lines", () => {
  const exact = "title:\n> Tidy up\n> \n> Asked by: owner\n\nAsked by: session:development";
  const html = renderToStaticMarkup(<NoteDetail note={{ ...withEnvelope, exact_action: exact }} />);

  expect(html).toContain('<div class="said">Tidy up</div>');
  expect(html).toContain('<div class="said">Asked by: owner</div>');
  expect(html).toContain("<div>title:</div>");
  expect(html).toContain("<div>Asked by: session:development</div>");
});

test("a Note without an envelope keeps the old Project and Task links", () => {
  const html = renderToStaticMarkup(<NoteDetail note={note} />);

  expect(html).not.toContain("Exact action");
  expect(html).not.toContain("Why you are seeing this");
});
