import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { Markdown } from "../components/Markdown";
import { outlineOf } from "./outline";

test("headings come in order with level and id", () => {
  expect(outlineOf("# A\n\n## B\n\n### C")).toEqual([
    { id: "a", level: 1, text: "A" },
    { id: "b", level: 2, text: "B" },
    { id: "c", level: 3, text: "C" },
  ]);
});

test("duplicate headings get distinct ids", () => {
  expect(outlineOf("## Overview\n\n## Overview").map((e) => e.id)).toEqual(["overview", "overview-1"]);
});

test("inline markup gives plain text", () => {
  const texts = outlineOf("## The `run` step\n\n## *Emphasis* and [link](x.md)").map((e) => e.text);
  expect(texts).toEqual(["The run step", "Emphasis and link"]);
});

test("a hash inside a fence and an empty heading are no entries", () => {
  expect(outlineOf("```\n# not\n```\n\n#\n\n# real")).toEqual([{ id: "real", level: 1, text: "real" }]);
});

test("raw HTML in a heading is text", () => {
  expect(outlineOf("## <b>raw</b>")[0]?.text).toBe("<b>raw</b>");
});

test("a heading with no slug text never gives an empty id", () => {
  for (const entry of outlineOf("# !!!\n\n# 🎉\n\n# ok")) {
    expect(entry.id).not.toBe("");
  }
});

test("every outline id is the id of a rendered heading", () => {
  const text = [
    "# Title",
    "## The `run` step",
    "## [Link](x.md) text",
    "## *Emphasis*",
    "## <b>raw</b>",
    "## Punctuation: yes/no?",
    "## Ünïcode café",
    "## Dup",
    "## Dup",
    "## !!!",
    "## 🎉",
  ].join("\n\n");
  const entries = outlineOf(text);
  const html = renderToStaticMarkup(<Markdown>{text}</Markdown>);

  expect(entries.length).toBeGreaterThan(0);
  for (const entry of entries) {
    expect(html).toContain(`id="${entry.id.replace(/&/g, "&amp;")}"`);
  }
  expect(html.match(/<h[1-6][ >]/g)?.length).toBe(11);
  expect(entries.length).toBeLessThanOrEqual(11);
});
