import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { ProjectOut } from "../client";
import { ProjectListView, rankAfter } from "./ProjectList";

const project = (id: number, title: string, rank: number | null, state = "active"): ProjectOut => ({
  app: "development",
  details: [],
  goal: "g",
  id,
  last_activity_at: "2025-01-01T09:00:00Z",
  paused: false,
  rank,
  state,
  title,
});
const ranked = [project(7, "First", 1), project(5, "Second", 2), project(9, "Third", 3)];
const finished = [project(2, "Old", null, "done"), project(3, "Dropped", null, "abandoned")];

const render = (projects: ProjectOut[], showFinished = false, moving = false) =>
  renderToStaticMarkup(
    <ProjectListView
      projects={projects}
      selected={undefined}
      showFinished={showFinished}
      moving={moving}
      onMove={() => {}}
    />,
  );
const enabled = (html: string) =>
  [...html.matchAll(/<button[^>]*>/g)]
    .map(([tag]) => tag)
    .filter((tag) => !tag.includes("disabled"))
    .map((tag) => tag.match(/aria-label="([^"]*)"/)?.[1]);

test("each move names the rank it asks for", () => {
  expect(rankAfter("top", 3)).toBe(1);
  expect(rankAfter("up", 3)).toBe(2);
  expect(rankAfter("down", 3)).toBe(4);
});

test("the first Project cannot go up and the last cannot go down", () => {
  expect(enabled(render(ranked))).toEqual([
    "Move First down",
    "Move Second to the top",
    "Move Second up",
    "Move Second down",
    "Move Third to the top",
    "Move Third up",
  ]);
});

test("no Project can be moved while a move is under way", () => {
  expect(enabled(render(ranked, false, true))).toEqual([]);
});

test("a paused Project says so and can still be ranked", () => {
  const html = render([{ ...project(7, "First", 1), paused: true }, project(5, "Second", 2)]);
  expect(html).toContain(">Paused<");
  expect(enabled(html)).toContain("Move First down");
});

test("finished Projects appear only when asked for, below and without move buttons", () => {
  const all = [...ranked, ...finished];
  expect(render(all)).not.toContain("Old");
  const html = render(all, true);
  expect(html.indexOf("Third")).toBeLessThan(html.indexOf("Done and abandoned"));
  expect(html.indexOf("Done and abandoned")).toBeLessThan(html.indexOf("Old"));
  expect(html).not.toContain("Move Old");
  expect(html).not.toContain("Move Dropped");
});

test("with only finished Projects the list says none is active", () => {
  expect(render(finished)).toContain("No active Projects");
  expect(render(finished, true)).toContain("Old");
});
