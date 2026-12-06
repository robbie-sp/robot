import { expect, test } from "vitest";
import { sweepMessage } from "./sweep";

test("sweepMessage counts the new items", () => {
  expect(sweepMessage({ new_items: 3, errors: [] })).toBe("3 new items");
});

test("sweepMessage shows the first error before the count", () => {
  expect(sweepMessage({ new_items: 1, errors: ["github: boom", "other"] })).toBe("github: boom");
});
