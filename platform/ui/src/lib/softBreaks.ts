import type { Break, Parent, Root, Text } from "mdast";
import { SKIP, visit } from "unist-util-visit";

/**
 * A remark plugin that shows a single newline in running text as a line break, so text typed in a textarea reads as typed.
 *
 * Only `text` nodes are touched; code, inline code and HTML text are other node types and keep their newlines.
 */
export function remarkSoftBreaks() {
  return (tree: Root) => {
    visit(tree, "text", (node: Text, index: number | undefined, parent: Parent | undefined) => {
      if (!node.value.includes("\n") || parent === undefined || index === undefined) {
        return;
      }
      const parts = node.value.split("\n");
      const atEnd = index === parent.children.length - 1;
      const replacement: Parent["children"] = [];
      parts.forEach((value, i) => {
        const last = i === parts.length - 1;
        if (i > 0 && !(last && value === "" && atEnd)) {
          replacement.push({ type: "break" } as Break);
        }
        if (value !== "") {
          replacement.push({ type: "text", value } as Text);
        }
      });
      parent.children.splice(index, 1, ...replacement);
      return [SKIP, index + replacement.length];
    });
  };
}
