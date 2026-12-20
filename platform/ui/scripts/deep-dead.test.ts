import path from "node:path";
import { describe, expect, it } from "vitest";
// @ts-expect-error plain .mjs script without type declarations
import { filterIssues } from "./deep-dead.mjs";

const empty = { files: [], dependencies: [], devDependencies: [], exports: [], types: [], unlisted: [], unresolved: [] };
const sample = JSON.stringify({
  issues: [
    { file: "src/a.ts", ...empty, exports: [{ name: "x" }] },
    { file: "src/b.ts", ...empty, exports: [{ name: "y" }] },
    { file: "src/lib/c.ts", ...empty, types: [{ name: "T" }] },
    { file: "src/library.ts", ...empty, exports: [{ name: "z" }] },
    { file: "package.json", ...empty, devDependencies: [{ name: "dep" }] },
  ],
});
const files = (kept: { file: string }[]) => kept.map((k) => k.file);

describe("filterIssues", () => {
  it("keeps a given file and files under a given directory, and drops the rest", () => {
    expect(files(filterIssues(sample, ["src/a.ts", "src/lib"]))).toEqual(["src/a.ts", "src/lib/c.ts"]);
  });

  it("does not let a directory match a longer sibling name", () => {
    expect(files(filterIssues(sample, ["src/lib"]))).not.toContain("src/library.ts");
  });

  it("treats a trailing slash like none", () => {
    expect(filterIssues(sample, ["src/lib/"])).toEqual(filterIssues(sample, ["src/lib"]));
  });

  it("accepts absolute paths as well as relative ones", () => {
    const abs = path.resolve(__dirname, "..", "src/b.ts");
    expect(files(filterIssues(sample, [abs]))).toEqual(["src/b.ts"]);
  });

  it("reports package.json findings only when it is given", () => {
    expect(files(filterIssues(sample, ["src"]))).not.toContain("package.json");
    expect(filterIssues(sample, ["package.json"])).toEqual([
      { file: "package.json", kind: "devDependencies", name: "dep" },
    ]);
  });

  it("returns nothing when no path matches", () => {
    expect(filterIssues(sample, ["e2e"])).toEqual([]);
  });

  it("throws on input that is not JSON", () => {
    expect(() => filterIssues("not json", ["src"])).toThrow();
  });
});
