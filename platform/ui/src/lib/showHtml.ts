import type { Html, InlineCode, Code, Parent, Root } from "mdast";
import { visit } from "unist-util-visit";

const INLINE_PARENTS = new Set(["paragraph", "heading", "tableCell", "emphasis", "strong", "link", "delete"]);

/**
 * A remark plugin that shows raw HTML as its source text instead of dropping it.
 *
 * Each `html` node becomes a `code` node (block position) or an `inlineCode` node (inline position),
 * keeping its source position. React then escapes the text, so nothing is inserted as HTML.
 */
export function remarkShowHtml() {
  return (tree: Root) => {
    visit(tree, "html", (node: Html, index: number | undefined, parent: Parent | undefined) => {
      if (parent === undefined || index === undefined) {
        return;
      }
      const replacement: Code | InlineCode = INLINE_PARENTS.has(parent.type)
        ? { type: "inlineCode", value: node.value, position: node.position }
        : { type: "code", lang: null, meta: null, value: node.value, position: node.position };
      parent.children[index] = replacement as Parent["children"][number];
    });
  };
}
