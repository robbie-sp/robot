import { expect, test } from "vitest";
import { stoppedBanner } from "./health";

test("stoppedBanner is null while every subscriber runs", () => {
  expect(stoppedBanner(undefined)).toBeNull();
  expect(stoppedBanner({ stopped: {} })).toBeNull();
});

test("stoppedBanner names each stopped subscriber and its error", () => {
  expect(stoppedBanner({ stopped: { "manager:development": "boom", other: "bang" } })).toBe(
    "Stopped until Core restarts: manager:development (boom); other (bang)",
  );
});
