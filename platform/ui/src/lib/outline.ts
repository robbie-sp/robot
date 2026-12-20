import type { Element, Root } from "hast";
import rehypeSlug from "rehype-slug";
import remarkParse from "remark-parse";
import remarkRehype from "remark-rehype";
import { unified } from "unified";
import { visit } from "unist-util-visit";
import { textOf } from "./hastText";
import { REMARK_PLUGINS } from "./markdownPlugins";

export type OutlineEntry = { id: string; level: 1 | 2 | 3 | 4 | 5 | 6; text: string };

const HEADING = /^h([1-6])$/;

/** The headings of a markdown text, in order, with the ids `Markdown` gives them. Empty headings are skipped. */
export function outlineOf(markdown: string): OutlineEntry[] {
  const processor = unified().use(remarkParse).use(REMARK_PLUGINS).use(remarkRehype).use(rehypeSlug);
  const tree = processor.runSync(processor.parse(markdown)) as Root;
  const entries: OutlineEntry[] = [];
  visit(tree, "element", (node: Element) => {
    const match = HEADING.exec(node.tagName);
    const id = node.properties.id;
    if (match === null || typeof id !== "string" || id === "") {
      return;
    }
    entries.push({ id, level: Number(match[1]) as OutlineEntry["level"], text: textOf(node) });
  });
  return entries;
}
