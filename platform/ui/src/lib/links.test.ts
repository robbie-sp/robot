import { expect, test } from "vitest";
import { resolveLink } from "./links";

const repository = { url: "https://github.com/robbie-sp/robot", ref: "main" };
const blob = "https://github.com/robbie-sp/robot/blob/main/";

test("an anchor stays on the page", () => {
  expect(resolveLink("#x", repository)).toEqual({ href: "#x", external: false });
});

test("http, https and mailto are kept and external", () => {
  for (const href of ["https://a", "http://a", "mailto:a@b"]) {
    expect(resolveLink(href, undefined)).toEqual({ href, external: true });
  }
});

test("other schemes are not links", () => {
  expect(resolveLink("javascript:alert(1)", repository)).toBeNull();
  expect(resolveLink("data:text/html,x", repository)).toBeNull();
});

test("a relative path opens the file on GitHub", () => {
  expect(resolveLink("context/specification.md", repository)).toEqual({
    href: `${blob}context/specification.md`,
    external: true,
  });
});

test("a leading ./ or / is stripped", () => {
  expect(resolveLink("./a/b.md", repository)?.href).toBe(`${blob}a/b.md`);
  expect(resolveLink("/a/b.md", repository)?.href).toBe(`${blob}a/b.md`);
});

test("a path that climbs out of the root is not a link", () => {
  expect(resolveLink("../x", repository)).toBeNull();
  expect(resolveLink("a/../../x", repository)).toBeNull();
});

test("a relative path without a repository is not a link", () => {
  expect(resolveLink("a/b.md", undefined)).toBeNull();
});

test("segments are encoded and the fragment is kept", () => {
  expect(resolveLink("a b/c.md#sec", repository)?.href).toBe(`${blob}a%20b/c.md#sec`);
});

test("a malformed escape is not a link", () => {
  expect(resolveLink("a/%zz", repository)).toBeNull();
});
