import { expect, test } from "vitest";
import { canBack, canForward, fresh, jump, label, load, recent, visit } from "./history";

const abc = () => visit(visit(visit(fresh("#/a"), "#/b"), "#/c"), "#/d");

test("a first visit gives one entry, back and forward disabled", () => {
  const nav = fresh("#/inbox");
  expect(nav.entries).toEqual(["#/inbox"]);
  expect(canBack(nav)).toBe(false);
  expect(canForward(nav)).toBe(false);
});

test("visiting several pages enables back only", () => {
  const nav = visit(visit(fresh("#/a"), "#/b"), "#/c");
  expect(canBack(nav)).toBe(true);
  expect(canForward(nav)).toBe(false);
});

test("jumping into the middle enables both, to the start disables back", () => {
  const nav = visit(visit(fresh("#/a"), "#/b"), "#/c");
  const mid = jump(nav, 1);
  expect(canBack(mid) && canForward(mid)).toBe(true);
  const start = jump(nav, 0);
  expect(canBack(start)).toBe(false);
  expect(canForward(start)).toBe(true);
  expect(jump(nav, -5).index).toBe(0);
  expect(jump(nav, 99).index).toBe(2);
});

test("visiting a new page from the middle drops forward entries", () => {
  const nav = visit(jump(visit(visit(fresh("#/a"), "#/b"), "#/c"), 1), "#/x");
  expect(nav.entries).toEqual(["#/a", "#/b", "#/x"]);
  expect(nav.index).toBe(2);
});

test("revisiting the current hash adds nothing, even after a jump", () => {
  const nav = fresh("#/a");
  expect(visit(nav, "#/a")).toBe(nav);
  const j = jump(visit(nav, "#/b"), 0);
  expect(visit(j, "#/a")).toBe(j);
});

test("the list is capped at 50 entries", () => {
  let nav = fresh("#/0");
  for (let i = 1; i < 80; i++) nav = visit(nav, `#/tasks/${i}`);
  expect(nav.entries).toHaveLength(50);
  expect(nav.entries[49]).toBe("#/tasks/79");
  expect(nav.index).toBe(49);
});

test("recent is newest first and capped", () => {
  const r = recent(abc(), 3);
  expect(r).toEqual([
    { hash: "#/d", index: 3 },
    { hash: "#/c", index: 2 },
    { hash: "#/b", index: 1 },
  ]);
});

test("label names each page and id", () => {
  expect(label("")).toBe("Inbox");
  expect(label("#/inbox/7")).toBe("Note 7");
  expect(label("#/projects")).toBe("Projects");
  expect(label("#/projects/3")).toBe("Project 3");
  expect(label("#/tasks")).toBe("Tasks");
  expect(label("#/tasks/12")).toBe("Task 12");
});

test("load returns a fresh Nav when storage is missing or corrupt", () => {
  expect(load("#/a")).toEqual(fresh("#/a"));
  const store: Record<string, string> = { "robot.nav": "{not json" };
  (globalThis as unknown as { sessionStorage: unknown }).sessionStorage = {
    getItem: (k: string) => store[k] ?? null,
    setItem: (k: string, v: string) => void (store[k] = v),
  };
  try {
    expect(load("#/a")).toEqual(fresh("#/a"));
    store["robot.nav"] = JSON.stringify({ entries: ["#/a", "#/b"], index: 0 });
    expect(load("#/b").entries).toEqual(["#/a", "#/b"]);
  } finally {
    delete (globalThis as { sessionStorage?: unknown }).sessionStorage;
  }
});
