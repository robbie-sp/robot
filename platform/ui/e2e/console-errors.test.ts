import { EventEmitter } from "node:events";
import { expect, test } from "vitest";
import { collectPageErrors } from "./console-errors";

const consoleMessage = (type: string, text: string) => ({ type: () => type, text: () => text });

test("an error console message is collected with its text", () => {
  const page = new EventEmitter();
  const errors = collectPageErrors(page);
  page.emit("console", consoleMessage("error", "Failed to load resource"));
  expect(errors).toEqual(["Failed to load resource"]);
});

test("an uncaught page error is collected with its message", () => {
  const page = new EventEmitter();
  const errors = collectPageErrors(page);
  page.emit("pageerror", new Error("x is not a function"));
  expect(errors).toEqual(["x is not a function"]);
});

test("log and warning messages are not collected", () => {
  const page = new EventEmitter();
  const errors = collectPageErrors(page);
  page.emit("console", consoleMessage("log", "hello"));
  page.emit("console", consoleMessage("warning", "careful"));
  expect(errors).toEqual([]);
});
