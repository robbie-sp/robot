import { expect, test } from "vitest";
import { keyToZoom, zoomIn, zoomOut } from "./zoom";

test("zooming from Fit goes to 100% in and 50% out", () => {
  expect(zoomIn(undefined)).toBe(1);
  expect(zoomOut(undefined)).toBe(0.5);
});

test("zooming steps through the levels and stops at the ends", () => {
  expect(zoomIn(1)).toBe(1.5);
  expect(zoomIn(4)).toBe(4);
  expect(zoomOut(1)).toBe(0.75);
  expect(zoomOut(0.25)).toBe(0.25);
});

test("keys map to zoom actions", () => {
  expect(keyToZoom("+")).toBe("in");
  expect(keyToZoom("=")).toBe("in");
  expect(keyToZoom("-")).toBe("out");
  expect(keyToZoom("0")).toBe("fit");
  expect(keyToZoom("a")).toBeUndefined();
});
