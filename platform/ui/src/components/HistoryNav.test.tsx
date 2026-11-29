import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { fresh, jump, visit } from "../lib/history";
import { HistoryNav } from "./HistoryNav";

const noop = () => undefined;
const render = (nav: ReturnType<typeof fresh>, initialOpen = false) =>
  renderToStaticMarkup(<HistoryNav nav={nav} onBack={noop} onForward={noop} onGo={noop} initialOpen={initialOpen} />);
const button = (html: string, name: string) => html.match(new RegExp(`<button[^>]*aria-label="${name}"[^>]*>`))?.[0] ?? "";
const three = visit(visit(fresh("#/inbox"), "#/projects/3"), "#/tasks/12");

test("at the start, back and forward are disabled", () => {
  const html = render(fresh("#/inbox"));
  expect(button(html, "Back")).toContain("disabled");
  expect(button(html, "Forward")).toContain("disabled");
});

test("in the middle both are enabled", () => {
  const html = render(jump(three, 1));
  expect(button(html, "Back")).not.toContain("disabled");
  expect(button(html, "Forward")).not.toContain("disabled");
});

test("at the end forward is disabled and back enabled", () => {
  const html = render(three);
  expect(button(html, "Forward")).toContain("disabled");
  expect(button(html, "Back")).not.toContain("disabled");
});

test("a one-entry history disables the History button", () => {
  expect(button(render(fresh("#/inbox")), "History")).toContain("disabled");
  expect(button(render(three), "History")).not.toContain("disabled");
});

test("the open menu lists labels newest first and marks the current", () => {
  const html = render(jump(three, 1), true);
  expect(html.indexOf("Task 12")).toBeLessThan(html.indexOf("Project 3"));
  expect(html.indexOf("Project 3")).toBeLessThan(html.indexOf(">Inbox<"));
  expect(html).toMatch(/aria-current="page"[^>]*>Project 3</);
  expect(html.match(/aria-current/g)).toHaveLength(1);
});
