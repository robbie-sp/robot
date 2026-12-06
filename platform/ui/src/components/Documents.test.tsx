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
  expect(html).toContain("<h1>The plan</h1>");
  expect(html).toContain("<li>one</li>");
});
