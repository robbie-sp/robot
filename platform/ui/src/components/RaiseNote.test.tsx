import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { ProjectOut } from "../client";
import { type FeedbackContext, formatContext } from "../lib/feedback";
import { defaultTarget, feedbackText, NoteFields, noteableProjects, RaiseNote, subjectOf } from "./RaiseNote";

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

const CTX: FeedbackContext = {
  hash: "#/tasks/7",
  page: "tasks",
  project: { id: 3, title: "P", state: "active" },
  task: null,
  step: null,
  note: null,
  at: "2025-01-01T12:00:00.000Z",
  viewport: "1280×800",
  selection: null,
};

test("feedback text is the words, a blank line, then the context block", () => {
  expect(feedbackText("Fix it", CTX)).toBe(`Fix it\n\n${formatContext(CTX)}`);
});

test("feedback defaults to the Project in view when a Note can be about it", () => {
  const projects = [{ id: 3, state: "active" }] as ProjectOut[];
  expect(defaultTarget(CTX, projects)).toBe("3");
  expect(defaultTarget(CTX, [{ id: 3, state: "abandoned" }].filter((p) => p.state !== "abandoned") as ProjectOut[])).toBe("new");
  expect(defaultTarget(CTX, [])).toBe("new");
  expect(defaultTarget({ ...CTX, project: null }, projects)).toBe("new");
});

test("the dialog in feedback mode shows the context; without it, it raises a note", () => {
  expect(renderToStaticMarkup(<RaiseNote context={CTX} onClose={() => undefined} />)).toContain("Send feedback");
  expect(renderToStaticMarkup(<RaiseNote context={CTX} onClose={() => undefined} />)).toContain("Screen: ");
  expect(renderToStaticMarkup(<RaiseNote onClose={() => undefined} />)).toContain("Raise a note");
});
