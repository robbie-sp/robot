import { expect, test } from "vitest";
import { parseRoute } from "./route";

test("unknown pages go to inbox", () => {
  expect(parseRoute("")).toEqual({ page: "inbox", id: undefined });
  expect(parseRoute("#/nope/3")).toEqual({ page: "inbox", id: 3 });
});

test("ids parse", () => {
  expect(parseRoute("#/tasks/12")).toEqual({ page: "tasks", id: 12 });
  expect(parseRoute("#/projects")).toEqual({ page: "projects", id: undefined });
});
