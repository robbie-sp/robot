import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { Markdown } from "./Markdown";

const repository = { url: "https://github.com/robbie-sp/robot", ref: "main" };
const render = (text: string, where?: typeof repository) =>
  renderToStaticMarkup(<Markdown repository={where}>{text}</Markdown>);

test("a table is wrapped for scrolling", () => {
  expect(render("| a |\n|---|\n| b |")).toMatch(/<div class="tablewrap"><button type="button" class="expand" aria-label="Expand table">Expand<\/button><div class="tablescroll"><table[^>]*>/);
});

test("a task list shows disabled checkboxes", () => {
  expect(render("- [x] a")).toMatch(/<input[^>]*checked=""[^>]*disabled=""|<input[^>]*disabled=""[^>]*checked=""/);
});

test("strikethrough is <del>", () => {
  expect(render("~~a~~")).toContain("<del>a</del>");
});

test("a bare URL becomes a link", () => {
  expect(render("see https://example.com now")).toContain('<a href="https://example.com"');
});

test("a relative link opens the GitHub file in a new tab", () => {
  const html = render("[s](context/specification.md)", repository);
  expect(html).toContain('href="https://github.com/robbie-sp/robot/blob/main/context/specification.md"');
  expect(html).toContain('target="_blank"');
  expect(html).toContain('rel="noopener noreferrer"');
});

test("a relative link without a repository is text", () => {
  const html = render("[s](context/specification.md)");
  expect(html).not.toContain("<a");
  expect(html).toContain("s");
});

test("a javascript: link is not clickable", () => {
  expect(render("[x](javascript:alert(1))", repository)).not.toContain("<a");
});

test("an anchor link keeps its href and opens on the page", () => {
  const html = render("[x](#h)");
  expect(html).toContain('href="#h"');
  expect(html).not.toContain("target");
});

test("raw HTML is shown as text, never as an element", () => {
  const html = render("<script>alert(1)</script>\n\n<img src=x onerror=y>\n\n<div>x</div>");
  expect(html).toContain("&lt;script&gt;");
  expect(html).toContain("&lt;img");
  expect(html).toContain("&lt;div&gt;");
  for (const tag of ["<script", "<img", "<div"]) {
    expect(html).not.toContain(tag);
  }
});

test("inline HTML is shown as inline code", () => {
  expect(render("a <b>c</b>")).toContain("<code>&lt;b&gt;</code>");
});

test("each block carries its source lines and text is not wrapped", () => {
  const html = render("# T\n\npara\n\n- a\n\n> q\n\n```\nx\n```\n\n| a |\n|---|\n| b |");
  const lines = (tag: string) => new RegExp(`<${tag}[^>]*data-line-start="(\\d+)"[^>]*data-line-end="(\\d+)"`).exec(html)?.slice(1);
  expect(lines("h1")).toEqual(["1", "1"]);
  expect(lines("p")).toEqual(["3", "3"]);
  expect(lines("ul")).toEqual(["5", "5"]);
  expect(lines("blockquote")).toEqual(["7", "7"]);
  expect(lines("pre")).toEqual(["9", "11"]);
  expect(lines("table")).toEqual(["13", "15"]);
  expect(html).toContain("<p data-line-start=\"3\" data-line-end=\"3\">para</p>");
  expect(html).toContain("<li>a</li>");
  expect(html).toContain("<code>x\n</code>");
});

test("empty text renders nothing", () => {
  expect(render("")).toBe("");
});

const decode = (html: string) =>
  html.replace(/<[^>]*>/g, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&amp;/g, "&");

test("a python fence is highlighted and its text is the source", () => {
  const source = "def f(x):\n    return x\n";
  const html = render("```python\n" + source + "```");
  expect(html).toContain('<span style="color:');
  expect(decode(html)).toBe(source);
});

test("a ts alias is highlighted", () => {
  expect(render("```ts\nconst a: number = 1\n```")).toContain('<span style="color:');
});

test("unknown and no-language fences stay plain", () => {
  for (const fence of ["```rust\nfn main() {}\n```", "```\nx\n```"]) {
    const html = render(fence);
    expect(html).toContain("<pre");
    expect(html).not.toContain("<span");
  }
});

test("a highlighted pre keeps its source lines", () => {
  expect(render("text\n\n```python\nx = 1\ny = 2\n```")).toMatch(/<pre[^>]*data-line-start="3"[^>]*data-line-end="6"/);
});

test("a script in a highlighted fence is escaped", () => {
  const html = render("```ts\nconst a = '<script>alert(1)</script>'\n```");
  expect(html).toContain("&lt;script&gt;");
  expect(html).not.toContain("<script");
});

test("inline code is not highlighted", () => {
  expect(render("a `x` b")).toContain("<code>x</code>");
});

test("a mermaid fence is a diagram that shows its source until drawn", () => {
  const html = render("intro\n\n```mermaid\nflowchart LR\n  A --> B\n```");
  expect(html).toMatch(/<figure class="diagram" data-line-start="3" data-line-end="6">/);
  expect(html).toContain("<pre><code>flowchart LR\n  A --&gt; B</code></pre>");
});

test("the mermaid language is matched in any case", () => {
  expect(render("```Mermaid\nA-->B\n```")).toContain('class="diagram"');
});

test("a diagram, another fence and a table render together", () => {
  const html = render("```mermaid\nA-->B\n```\n\n```rust\nfn main() {}\n```\n\n| a |\n|---|\n| 1 |");
  expect(html).toContain('class="diagram"');
  expect(html).toContain("<pre data-line-start");
  expect(html).toContain("<table");
});

test("headings carry a slug id, with -1 on a duplicate, and keep their line range", () => {
  const html = renderToStaticMarkup(<Markdown>{"# Title\n\n## Overview\n\n## Overview"}</Markdown>);

  expect(html).toContain('<h1 id="title" data-line-start="1" data-line-end="1">');
  expect(html).toContain('id="overview"');
  expect(html).toContain('id="overview-1"');
});

test("every table has an Expand button and none is open", () => {
  const html = render("| a |\n|---|\n| b |\n\ntext\n\n| c |\n|---|\n| d |\n\n| e |\n|---|\n| f |");
  expect(html.match(/aria-label="Expand table"/g)).toHaveLength(3);
  expect(html).not.toContain("<dialog");
});

test("a table in a list item has one Expand button", () => {
  const html = render("- item\n\n  | a | b |\n  |---|---|\n  | 1 | 2 |");
  expect(html.match(/aria-label="Expand table"/g)).toHaveLength(1);
});

const SCREENSHOT = "https://github.com/robbie-sp/robot/blob/abc123/my-slug/after/home.png?raw=true";

test.each([
  ["a double-quoted title", `![a](http://x.test/i.png "t")`],
  ["a single-quoted title", "![a](http://x.test/i.png 't')"],
  ["a title in parentheses", "![a](http://x.test/i.png (t))"],
  ["the address on the next line", "![a](\nhttp://x.test/i.png)"],
  ["the address in angle brackets", "![a](<http://x.test/i.png>)"],
  ["a full reference", "![a][r]\n\n[r]: http://x.test/i.png"],
  ["a collapsed reference", "![a][]\n\n[a]: http://x.test/i.png"],
  ["a shortcut reference", "![a]\n\n[a]: http://x.test/i.png"],
])("an outside image with %s is its alt text and address, and loads nothing", (_form, text) => {
  const html = render(text, repository);
  expect(html).not.toContain("<img");
  expect(html).toContain(">a (http://x.test/i.png)</p>");
});

test.each([
  ["another repository's screenshot", "https://github.com/other/robot/blob/abc123/my-slug/after/home.png?raw=true"],
  ["a repository whose name starts the same", "https://github.com/robbie-sp/robot2/blob/abc123/my-slug/after/home.png?raw=true"],
  ["a screenshot address inside another", `https://x.test/${SCREENSHOT}`],
  ["a ref that is not a commit", "https://github.com/robbie-sp/robot/blob/main/my-slug/after/home.png?raw=true"],
  ["a file outside before and after", "https://github.com/robbie-sp/robot/blob/abc123/my-slug/during/home.png?raw=true"],
  ["a path that climbs", "https://github.com/robbie-sp/robot/blob/abc123/my-slug/after/../../home.png?raw=true"],
  ["a file that is not a PNG", "https://github.com/robbie-sp/robot/blob/abc123/my-slug/after/home.svg?raw=true"],
  ["a missing raw=true", "https://github.com/robbie-sp/robot/blob/abc123/my-slug/after/home.png"],
  ["more after raw=true", `${SCREENSHOT}#x`],
  ["a path that climbs out of the repository", "https://github.com/robbie-sp/robot/blob/../../../other/x/blob/abc123/my-slug/after/home.png?raw=true"],
  ["a relative path", "docs/home.png"],
  ["a data: address", "data:image/png;base64,AAAA"],
])("%s is not loaded", (_case, address) => {
  const html = render(`![shot](${address})`, repository);
  expect(html).not.toContain("<img");
  expect(html).toContain(`>shot (${address})</p>`);
});

test("a refused image without alt text is its address", () => {
  expect(render("![](http://x.test/i.png)", repository)).toContain(">http://x.test/i.png</p>");
});

test.each([
  ["inline", `![home](${SCREENSHOT})`],
  ["by reference", `![home][r]\n\n[r]: ${SCREENSHOT}`],
])("a published screenshot given %s is drawn", (_form, text) => {
  expect(render(text, repository)).toContain(`<img src="${SCREENSHOT}" alt="home"/>`);
});

test("a published screenshot of the state before the change is drawn", () => {
  const before = SCREENSHOT.replace("/after/", "/before/");
  expect(render(`![home](${before})`, repository)).toContain(`<img src="${before}" alt="home"/>`);
});

test("a published screenshot is not loaded while the repository is unknown", () => {
  const html = render(`![home](${SCREENSHOT})`);
  expect(html).not.toContain("<img");
  expect(html).toContain(`home (${SCREENSHOT})`);
});

test("a link around a refused image keeps the text as its label", () => {
  const html = render("[![a](http://x.test/i.png)](https://example.com)", repository);
  expect(html).not.toContain("<img");
  expect(html).toMatch(/<a href="https:\/\/example\.com"[^>]*>a \(http:\/\/x\.test\/i\.png\)<\/a>/);
});

test("a link around a published screenshot is a clickable image", () => {
  expect(render(`[![home](${SCREENSHOT})](https://example.com)`, repository)).toMatch(/<a href="https:\/\/example\.com"[^>]*><img [^>]*alt="home"\/><\/a>/);
});
