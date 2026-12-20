import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { ProjectOut } from "../client";
import { NoteFields, noteableProjects, subjectOf } from "./RaiseNote";

const FIELDS = [
  { name: "place", label: "Place", choices: ["a/b", "c/d"] },
  { name: "why", label: "Why", choices: null },
];

test("a note field with choices renders as a select, any other as an input", () => {
  const html = renderToStaticMarkup(
    <NoteFields fields={FIELDS} values={{ place: "c/d", why: "" }} onChange={() => undefined} />,
  );

  expect(html).toContain('<select class="input" title="Place">');
  expect(html).toContain("<option selected=\"\">c/d</option>");
  expect(html).toContain('<input class="input" placeholder="Why" value=""/>');
});

test("the subject defaults each field to its first choice", () => {
  expect(subjectOf(FIELDS, {})).toEqual({ place: "a/b", why: "" });
  expect(subjectOf(FIELDS, { place: "c/d", why: "soon" })).toEqual({ place: "c/d", why: "soon" });
});

test("a Note can be about an active or done Project, not an abandoned one", () => {
  const projects = ["active", "done", "abandoned"].map((state, id) => ({ id, state }) as ProjectOut);
  expect(noteableProjects(projects).map((p) => p.state)).toEqual(["active", "done"]);
});
