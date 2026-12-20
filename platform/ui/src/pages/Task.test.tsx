import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { StepOut } from "../client";
import { Step } from "./Task";

const step = (result: StepOut["result"]): StepOut => ({ id: 1, input: {}, kind: "execute", project_id: null, result, sessions: [], state: "done", task_id: 1 });

test("a step result's summary is markdown", () => {
  const html = renderToStaticMarkup(<Step step={step({ summary: "**bold**" })} />);
  expect(html).toContain("<strong>bold</strong>");
  expect(html).not.toContain("**bold**</p>");
});

test("a step without a result shows no Result section", () => {
  expect(renderToStaticMarkup(<Step step={step(null)} />)).not.toContain("Result");
});
