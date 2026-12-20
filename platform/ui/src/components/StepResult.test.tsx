import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { StepResult, jsonFence, summaryOf } from "./StepResult";

test("summaryOf gives a non-blank string summary only", () => {
  expect(summaryOf({ summary: "Done" })).toBe("Done");
  for (const result of [{}, { summary: 3 }, { summary: "" }, { summary: "  " }]) {
    expect(summaryOf(result)).toBeNull();
  }
});

test("jsonFence is longer than any backtick run inside", () => {
  expect(jsonFence({ status: "done" }).startsWith("```json\n")).toBe(true);
  expect(jsonFence({ summary: "```x```" }).startsWith("````json\n")).toBe(true);
  expect(jsonFence({ summary: "````x" }).startsWith("`````json\n")).toBe(true);
});

test("a summary is markdown, with the full result collapsed after it", () => {
  const html = renderToStaticMarkup(<StepResult result={{ summary: "| a |\n|---|\n| 1 |" }} />);
  expect(html).toContain("<table");
  expect(html).toContain("Full result");
  expect(html).toMatch(/<pre[^>]*>.*<code/s);
  expect(html).not.toContain('class="json"');
});

test("a summary holding a fence does not end the JSON block early", () => {
  const html = renderToStaticMarkup(<StepResult result={{ summary: "```\nx\n```" }} />);
  expect(html.match(/<pre/g)?.length).toBe(2);
});

test("without a summary only the JSON block shows", () => {
  const html = renderToStaticMarkup(<StepResult result={{ status: "done" }} />);
  expect(html).toContain("status");
  expect(html).not.toContain("Full result");
  expect(html).not.toContain('class="json"');
});

test("an empty result renders", () => {
  expect(renderToStaticMarkup(<StepResult result={{}} />)).toContain("{}");
});
