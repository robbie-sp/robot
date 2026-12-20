import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { DiagramView, MermaidDiagram } from "./MermaidDiagram";

test("the first view is the plain source", () => {
  const html = renderToStaticMarkup(<MermaidDiagram source={"A --> B"} data-line-start={3} data-line-end={6} />);
  expect(html).toContain('<figure class="diagram" data-line-start="3" data-line-end="6">');
  expect(html).toContain("<pre><code>A --&gt; B</code></pre>");
  expect(html).not.toContain("<img");
});

test("a drawn diagram is an image", () => {
  const html = renderToStaticMarkup(<DiagramView state={{ kind: "drawn", svg: "<svg/>" }} source="A" data-line-start={1} data-line-end={3} />);
  expect(html).toMatch(/<img alt="Diagram" src="data:image\/svg\+xml/);
  expect(html).toContain('data-line-start="1"');
  expect(html).not.toContain("<pre");
});

test("a failed diagram shows its source and the error as an alert", () => {
  const html = renderToStaticMarkup(<DiagramView state={{ kind: "failed", message: "Parse error on line 2" }} source="A -->" />);
  expect(html).toContain("diagram failed");
  expect(html).toContain("<code>A --&gt;</code>");
  expect(html).toContain('<p role="alert">Parse error on line 2</p>');
});
