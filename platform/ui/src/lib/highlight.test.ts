import type { Element, Root } from "hast";
import remarkParse from "remark-parse";
import remarkRehype from "remark-rehype";
import { unified } from "unified";
import { visit } from "unist-util-visit";
import { expect, test } from "vitest";
import { HIGHLIGHTED_LANGUAGES, makeRehypeHighlight, rehypeHighlight } from "./highlight";

const SAMPLES: Record<string, string> = { json: '{"a": 1}', css: "a { color: red }", sql: "select 1;", toml: 'a = "b"' };

function run(markdown: string, plugin = rehypeHighlight): Root {
  const processor = unified().use(remarkParse).use(remarkRehype).use(plugin);
  return processor.runSync(processor.parse(markdown)) as Root;
}

function spans(tree: Root): Element[] {
  const found: Element[] = [];
  visit(tree, "element", (node: Element) => {
    if (node.tagName === "span") found.push(node);
  });
  return found;
}

function textOf(tree: Root): string {
  let text = "";
  visit(tree, "text", (node: { value: string }) => {
    text += node.value;
  });
  return text;
}

test("the language set holds the required names and not mermaid or rust", () => {
  for (const name of ["python", "py", "typescript", "ts", "tsx", "javascript", "js", "json", "bash", "sh", "shell", "yaml", "yml", "diff", "markdown", "toml", "css", "sql"]) {
    expect(HIGHLIGHTED_LANGUAGES).toContain(name);
  }
  expect(HIGHLIGHTED_LANGUAGES).not.toContain("mermaid");
  expect(HIGHLIGHTED_LANGUAGES).not.toContain("rust");
});

test("a python fence gets coloured spans and keeps its text", () => {
  const source = "def f(x):\n    return x\n";
  const tree = run("```python\n" + source + "```");
  expect(spans(tree).some((s) => String(s.properties?.style).includes("color:"))).toBe(true);
  expect(textOf(tree)).toBe(source);
});

test("every listed language is highlighted", () => {
  for (const name of HIGHLIGHTED_LANGUAGES) {
    const tree = run("```" + name + "\n" + (SAMPLES[name] ?? "x = 1") + "\n```");
    expect(spans(tree).length, name).toBeGreaterThan(0);
  }
});

test("mermaid, rust and no language stay plain", () => {
  for (const fence of ["```mermaid\nA-->B\n```", "```rust\nfn main() {}\n```", "```\nx = 1\n```"]) {
    expect(spans(run(fence))).toHaveLength(0);
  }
});

test("the language is matched case-insensitively", () => {
  expect(spans(run("```Python\nx = 1\n```")).length).toBeGreaterThan(0);
});

test("a block the highlighter fails on stays plain and the next one is highlighted", () => {
  const stub = {
    codeToHast: (code: string) => {
      if (code.includes("BOOM")) throw new Error("bad regex");
      return { type: "root", children: [{ type: "element", tagName: "pre", properties: {}, children: [{ type: "element", tagName: "code", properties: {}, children: [{ type: "element", tagName: "span", properties: {}, children: [{ type: "text", value: code }] }] }] }] } as never;
    },
  };
  const tree = run("```python\nBOOM\n```\n\n```python\nok\n```", makeRehypeHighlight(stub as never));
  expect(spans(tree)).toHaveLength(1);
  expect(textOf(tree)).toContain("BOOM");
});
