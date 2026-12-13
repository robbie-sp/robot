import type { ThemeRegistrationRaw } from "shiki/core";

/** Shiki theme built from the client palette (see `:root` in `styles.css`), on the `--sunk` background of code blocks. */
export const robotLight: ThemeRegistrationRaw = {
  name: "robot-light",
  type: "light",
  colors: { "editor.background": "#f6efe8", "editor.foreground": "#2d2620" },
  settings: [
    { settings: { background: "#f6efe8", foreground: "#2d2620" } },
    { scope: ["comment", "punctuation.definition.comment"], settings: { foreground: "#8a7e72", fontStyle: "italic" } },
    { scope: ["keyword", "storage", "storage.type", "keyword.operator.new", "keyword.control"], settings: { foreground: "#94432c" } },
    { scope: ["string", "string.quoted", "punctuation.definition.string"], settings: { foreground: "#0b7285" } },
    { scope: ["constant.numeric", "constant.language", "constant.character.escape"], settings: { foreground: "#9c36b5" } },
    { scope: ["entity.name.function", "support.function", "meta.function-call"], settings: { foreground: "#3b55c4" } },
    { scope: ["entity.name.type", "entity.name.class", "support.type", "support.class", "entity.other.inherited-class"], settings: { foreground: "#a06e00" } },
    { scope: ["entity.name.tag", "support.type.property-name", "meta.object-literal.key", "entity.name.tag.yaml"], settings: { foreground: "#3b55c4" } },
    { scope: ["markup.heading", "entity.name.section"], settings: { foreground: "#94432c", fontStyle: "bold" } },
    { scope: ["markup.inserted", "meta.diff.header.to-file"], settings: { foreground: "#3d8a2a" } },
    { scope: ["markup.deleted", "meta.diff.header.from-file"], settings: { foreground: "#c0362c" } },
    { scope: ["meta.diff.range", "meta.diff.header"], settings: { foreground: "#7a6e63" } },
  ],
};
