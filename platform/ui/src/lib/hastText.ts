/** The plain text of a hast node. */
export function textOf(node: { type: string; value?: string; children?: unknown[] }): string {
  if (node.type === "text") {
    return node.value ?? "";
  }
  return (node.children ?? []).map((child) => textOf(child as Parameters<typeof textOf>[0])).join("");
}
