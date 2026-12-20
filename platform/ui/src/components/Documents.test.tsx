import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { DocumentOut } from "../client";
import { DocumentsView } from "./Documents";

const documents: DocumentOut[] = [
  { id: 1, task_id: null, kind: "project_design", version: 1, state: "accepted" },
  { id: 2, task_id: 7, kind: "task_plan", version: 2, state: "staged" },
];

test("each version is a row with its kind, owner, version and state", () => {
  const html = renderToStaticMarkup(<DocumentsView documents={documents} selected={null} text={undefined} onSelect={() => {}} />);

  expect(html).toContain("project_design");
  expect(html).toContain("Project");
  expect(html).toContain("Task 7");
  expect(html).toContain("v2");
  expect(html).toContain("staged");
  expect(html).not.toContain("prose");
});

test("the selected version is shown as rendered markdown", () => {
  const html = renderToStaticMarkup(
    <DocumentsView documents={documents} selected={2} text={"# The plan\n\n- one"} onSelect={() => {}} />,
  );

  expect(html).toContain('class="cl on"');
  expect(html).toContain('<h1 id="the-plan" data-line-start="1" data-line-end="1">The plan</h1>');
  expect(html).toContain("<li>one</li>");
});

test("a table and a relative link in a document are formatted and resolved", () => {
  const html = renderToStaticMarkup(
    <DocumentsView
      documents={documents}
      selected={2}
      text={"| a |\n|---|\n| b |\n\n[spec](context/specification.md)"}
      repository={{ url: "https://github.com/robbie-sp/robot", ref: "main" }}
      onSelect={() => {}}
    />,
  );

  expect(html).toContain("<table");
  expect(html).toContain('href="https://github.com/robbie-sp/robot/blob/main/context/specification.md"');
});

test("a document with headings shows its outline before the text", () => {
  const html = renderToStaticMarkup(
    <DocumentsView documents={documents} selected={2} text={"# T\n\n## One\n\n## Two"} onSelect={() => {}} />,
  );

  expect(html).toContain('class="reader"');
  expect(html.indexOf('class="outline"')).toBeGreaterThan(-1);
  expect(html.indexOf('class="outline"')).toBeLessThan(html.indexOf('class="prose"'));
});

test("a document with one heading has no outline", () => {
  const html = renderToStaticMarkup(<DocumentsView documents={documents} selected={2} text={"# T\n\ntext"} onSelect={() => {}} />);

  expect(html).not.toContain('class="outline"');
});
