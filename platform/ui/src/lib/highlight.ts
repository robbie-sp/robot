import type { Element, Root } from "hast";
import { createHighlighterCoreSync, type HighlighterCore } from "shiki/core";
import { createJavaScriptRegexEngine } from "shiki/engine/javascript";
import bash from "shiki/langs/bash.mjs";
import css from "shiki/langs/css.mjs";
import diff from "shiki/langs/diff.mjs";
import javascript from "shiki/langs/javascript.mjs";
import json from "shiki/langs/json.mjs";
import markdown from "shiki/langs/markdown.mjs";
import python from "shiki/langs/python.mjs";
import sql from "shiki/langs/sql.mjs";
import toml from "shiki/langs/toml.mjs";
import tsx from "shiki/langs/tsx.mjs";
import typescript from "shiki/langs/typescript.mjs";
import yaml from "shiki/langs/yaml.mjs";
import { visit } from "unist-util-visit";
import { robotLight } from "./robotLightTheme";

/** The language names and aliases that are highlighted; any other fence stays plain code. */
export const HIGHLIGHTED_LANGUAGES: readonly string[] = [
  "python", "py", "typescript", "ts", "tsx", "javascript", "js", "json", "bash", "sh", "shell",
  "yaml", "yml", "diff", "markdown", "md", "toml", "css", "sql",
];

const highlighter = createHighlighterCoreSync({
  themes: [robotLight],
  langs: [python, typescript, tsx, javascript, json, bash, yaml, diff, markdown, toml, css, sql],
  engine: createJavaScriptRegexEngine(),
});

/** What the plugin needs of a highlighter; a stub can stand in for it. */
export type Highlighter = Pick<HighlighterCore, "codeToHast">;

function languageOf(code: Element): string | undefined {
  const classes = code.properties?.className;
  const found = Array.isArray(classes)
    ? classes.find((name) => typeof name === "string" && name.startsWith("language-"))
    : undefined;
  return typeof found === "string" ? found.slice("language-".length).toLowerCase() : undefined;
}

function textOf(code: Element): string {
  return code.children.map((child) => (child.type === "text" ? child.value : "")).join("");
}

/**
 * A rehype plugin that highlights fenced code. A block with no language, a language outside
 * `HIGHLIGHTED_LANGUAGES`, or one the highlighter fails on is left as plain code. The new `pre`
 * keeps the source position of the one it replaces.
 */
export function makeRehypeHighlight(use: Highlighter) {
  return () => (tree: Root) => {
    visit(tree, "element", (pre: Element) => {
      const code = pre.tagName === "pre" ? pre.children[0] : undefined;
      if (code?.type !== "element" || code.tagName !== "code") {
        return;
      }
      const lang = languageOf(code);
      if (lang === undefined || !HIGHLIGHTED_LANGUAGES.includes(lang)) {
        return;
      }
      try {
        const source = textOf(code);
        const replacement = use.codeToHast(source, { lang, theme: robotLight.name ?? "robot-light" }).children[0];
        if (replacement?.type !== "element") {
          return;
        }
        pre.properties = replacement.properties;
        pre.children = replacement.children;
      } catch {
        // Leave this block plain; the rest of the document still highlights.
      }
    });
  };
}

export const rehypeHighlight = makeRehypeHighlight(highlighter);
