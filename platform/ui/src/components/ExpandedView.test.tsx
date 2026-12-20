import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { ExpandedView } from "./ExpandedView";

test("the expanded view is a labelled dialog with the block's lines, Close, the toolbar and the content", () => {
  const html = renderToStaticMarkup(
    <ExpandedView title="Table" lines={{ "data-line-start": 3, "data-line-end": 6 }} onClose={() => {}} toolbar={<i>tools</i>}>
      <p>content</p>
    </ExpandedView>,
  );
  expect(html).toContain("<dialog");
  expect(html).toContain('aria-label="Table"');
  expect(html).toContain('data-line-start="3"');
  expect(html).toContain('data-line-end="6"');
  expect(html).toContain(">Close</button>");
  expect(html).toContain("<i>tools</i>");
  expect(html).toContain("<p>content</p>");
});
