import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, expect, test, vi } from "vitest";
import type { OutlineEntry } from "../lib/outline";
import { Outline, go } from "./Outline";

afterEach(() => vi.unstubAllGlobals());

const entry = (id: string, level: OutlineEntry["level"]): OutlineEntry => ({ id, level, text: id.toUpperCase() });
const container = { current: null };

test("one button per entry, indented from the shallowest level", () => {
  const html = renderToStaticMarkup(<Outline entries={[entry("a", 2), entry("b", 3), entry("c", 2)]} container={container} />);

  expect(html.match(/<button type="button">/g)).toHaveLength(3);
  expect(html.match(/padding-left:\d+(px)?/g)).toEqual(["padding-left:0", "padding-left:12px", "padding-left:0"]);
  expect(html).toContain("<summary>Outline</summary>");
  expect(html).not.toContain("open");
});

test("fewer than two entries show nothing", () => {
  expect(renderToStaticMarkup(<Outline entries={[entry("a", 1)]} container={container} />)).toBe("");
  expect(renderToStaticMarkup(<Outline entries={[]} container={container} />)).toBe("");
});

function fake() {
  const element = { scrollIntoView: vi.fn(), setAttribute: vi.fn(), focus: vi.fn() };
  const querySelector = vi.fn((_selector: string) => element as unknown);
  return { element, querySelector, root: { querySelector } as unknown as HTMLElement };
}

test("go scrolls to the heading, makes it focusable and focuses it", () => {
  vi.stubGlobal("CSS", { escape: (value: string) => value });
  vi.stubGlobal("matchMedia", () => ({ matches: false }));
  const { element, querySelector, root } = fake();

  go(root, "a-1");

  expect(querySelector).toHaveBeenCalledWith('[id="a-1"]');
  expect(element.scrollIntoView).toHaveBeenCalledOnce();
  expect(element.scrollIntoView).toHaveBeenCalledWith({ block: "start", behavior: "smooth" });
  expect(element.setAttribute).toHaveBeenCalledWith("tabindex", "-1");
  expect(element.focus).toHaveBeenCalledWith({ preventScroll: true });
});

test("go does not animate when the owner prefers reduced motion", () => {
  vi.stubGlobal("CSS", { escape: (value: string) => value });
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  const { element, root } = fake();

  go(root, "a");

  expect(element.scrollIntoView).toHaveBeenCalledWith({ block: "start", behavior: "auto" });
});

test("go does nothing for an unknown id or no container", () => {
  vi.stubGlobal("CSS", { escape: (value: string) => value });
  const { element, querySelector, root } = fake();
  querySelector.mockReturnValue(null);

  go(root, "missing");
  go(null, "a");

  expect(element.scrollIntoView).not.toHaveBeenCalled();
  expect(element.focus).not.toHaveBeenCalled();
});
