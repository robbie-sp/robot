import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { Markdown } from "../components/Markdown";

const render = (text: string, breaks = true) => renderToStaticMarkup(createElement(Markdown, { breaks, children: text }));

test("a single newline is a line break", () => {
  expect(render("a\nb")).toMatch(/a<br\/>\s*b/);
});

test("a blank line is a paragraph, not a break", () => {
  const html = render("a\n\nb");
  expect(html.match(/<p/g)).toHaveLength(2);
  expect(html).not.toContain("<br/>");
});

test("a list is still a list", () => {
  const html = render("- x\n- y");
  expect(html).toContain("<ul");
  expect(html.match(/<li>/g)).toHaveLength(2);
  expect(html).not.toContain("<br/>");
});

test("a table keeps its shape", () => {
  const html = render("| a | b |\n|---|---|\n| x | y |");
  expect(html).toContain("<table");
  expect(html).not.toContain("<br/>");
});

test("code keeps its newlines with no break", () => {
  const html = render("```\nl1\nl2\n```\n\n`a\nb`");
  expect(html).not.toContain("<br/>");
  expect(html).toContain("l1");
});

test("HTML is shown as text", () => {
  const html = render("<b>x</b>\ny");
  expect(html).not.toContain("<b>x</b>");
  expect(html).toContain("&lt;b&gt;");
});

test("a trailing newline leaves no break", () => {
  expect(render("a\n")).not.toContain("<br/>");
});

test("a break stays before a following element", () => {
  expect(render("a\n*b*")).toMatch(/a<br\/>\s*<em>b<\/em>/);
});

test("without breaks a newline is not a break", () => {
  expect(render("a\nb", false)).not.toContain("<br/>");
});
