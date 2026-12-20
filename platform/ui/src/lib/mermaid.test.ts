import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { MERMAID_CONFIG } from "./mermaidTheme";

const render = vi.fn(async (id: string, source: string) => ({ svg: `<svg data-id="${id}">${source}</svg>` }));
const initialize = vi.fn();
vi.mock("mermaid", () => ({ default: { initialize, render } }));

beforeEach(() => {
  vi.resetModules();
  render.mockClear();
  initialize.mockClear();
  // vitest has no DOM; the cleanup after a render looks the leftover element up.
  vi.stubGlobal("document", { getElementById: () => null });
});

afterEach(() => vi.unstubAllGlobals());

test("dataUrl is an svg image URL that decodes back", async () => {
  const { dataUrl } = await import("./mermaid");
  const svg = '<svg a="#"><text>100% <b></text></svg>';
  const url = dataUrl(svg);
  expect(url.startsWith("data:image/svg+xml;charset=utf-8,")).toBe(true);
  expect(decodeURIComponent(url.slice("data:image/svg+xml;charset=utf-8,".length))).toBe(svg);
});

test("errorText reads an Error, a string and an object", async () => {
  const { errorText } = await import("./mermaid");
  expect(errorText(new Error("bad"))).toBe("bad");
  expect(errorText("plain")).toBe("plain");
  expect(errorText({})).toBe("[object Object]");
});

test("diagramState resolves drawn, and resolves failed rather than rejecting", async () => {
  const { diagramState } = await import("./mermaid");
  expect(await diagramState(async () => "<svg/>")).toEqual({ kind: "drawn", svg: "<svg/>" });
  expect(await diagramState(async () => Promise.reject(new Error("Parse error")))).toEqual({ kind: "failed", message: "Parse error" });
});

test("a diagram is drawn once per source and initialised once", async () => {
  const { drawDiagram, cachedDiagram } = await import("./mermaid");
  expect(cachedDiagram("A-->B")).toBeUndefined();
  const first = await drawDiagram("a1", "A-->B");
  const second = await drawDiagram("a2", "A-->B");
  await drawDiagram("a3", "C-->D");
  expect(second).toBe(first);
  expect(cachedDiagram("A-->B")).toBe(first);
  expect(render).toHaveBeenCalledTimes(2);
  expect(initialize).toHaveBeenCalledTimes(1);
  expect(initialize).toHaveBeenCalledWith(MERMAID_CONFIG);
});

test("a failed render is not cached and rejects", async () => {
  const { drawDiagram, cachedDiagram } = await import("./mermaid");
  render.mockRejectedValueOnce(new Error("Parse error"));
  await expect(drawDiagram("b1", "bad")).rejects.toThrow("Parse error");
  expect(cachedDiagram("bad")).toBeUndefined();
});

test("a leftover element from a failed render is removed", async () => {
  const { drawDiagram } = await import("./mermaid");
  const leftover = { remove: vi.fn() };
  vi.stubGlobal("document", { getElementById: (id: string) => (id === "dc1" ? leftover : null) });
  render.mockRejectedValueOnce(new Error("x"));
  await expect(drawDiagram("c1", "bad2")).rejects.toThrow();
  expect(leftover.remove).toHaveBeenCalled();
});

test("the config runs Mermaid at the strict level", () => {
  expect(MERMAID_CONFIG.securityLevel).toBe("strict");
  expect(MERMAID_CONFIG.startOnLoad).toBe(false);
});
