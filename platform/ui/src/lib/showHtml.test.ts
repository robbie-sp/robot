import type { Root } from "mdast";
import remarkParse from "remark-parse";
import { unified } from "unified";
import { expect, test } from "vitest";
import { remarkShowHtml } from "./showHtml";

function tree(markdown: string): Root {
  const processor = unified().use(remarkParse).use(remarkShowHtml);
  return processor.runSync(processor.parse(markdown)) as Root;
}

test("block HTML becomes a code node that keeps its position", () => {
  const [node] = tree("<div>x</div>").children;
  expect(node).toMatchObject({ type: "code", value: "<div>x</div>" });
  expect(node?.position?.start.line).toBe(1);
});

test("inline HTML becomes inline code", () => {
  const [paragraph] = tree("a <b>c</b>").children;
  expect(paragraph).toMatchObject({ type: "paragraph" });
  const kinds = (paragraph as { children: { type: string; value?: string }[] }).children;
  expect(kinds.filter((c) => c.type === "inlineCode").map((c) => c.value)).toEqual(["<b>", "</b>"]);
});

test("HTML in a list item and a quote is a code node", () => {
  const [list, quote] = tree("- <div>a</div>\n\n> <div>b</div>").children;
  const item = (list as { children: { children: { type: string }[] }[] }).children[0]?.children[0];
  const inQuote = (quote as { children: { type: string }[] }).children[0];
  expect(item?.type).toBe("code");
  expect(inQuote?.type).toBe("code");
});

test("an HTML comment is shown as code", () => {
  expect(tree("<!-- note -->").children[0]).toMatchObject({ type: "code", value: "<!-- note -->" });
});
