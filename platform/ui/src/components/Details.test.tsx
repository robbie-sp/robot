import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { Details } from "./Details";

test("a detail with a url renders as an external link", () => {
  const html = renderToStaticMarkup(<Details details={[{ label: "PR", value: "#7", url: "https://x/pull/7" }]} />);

  expect(html).toContain('<a class="ext" href="https://x/pull/7"');
  expect(html).toContain('target="_blank"');
  expect(html).toContain("PR #7</a>");
});

test("a detail without a url renders as a tag", () => {
  const html = renderToStaticMarkup(<Details details={[{ label: "Repo", value: "robbie-sp/robot", url: null }]} />);

  expect(html).toContain('<span class="tag" title="Repo">robbie-sp/robot</span>');
  expect(html).not.toContain("<a ");
});
