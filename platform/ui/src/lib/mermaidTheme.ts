import type { MermaidConfig } from "mermaid";

/** Mermaid configuration built from the client palette (see `:root` in `styles.css`). An image cannot read CSS variables, so these are hex copies. */
export const MERMAID_CONFIG: MermaidConfig = {
  startOnLoad: false,
  securityLevel: "strict",
  suppressErrorRendering: true,
  logLevel: "fatal",
  theme: "base",
  themeVariables: {
    background: "#ffffff",
    primaryColor: "#f6e1d8",
    primaryBorderColor: "#dca592",
    primaryTextColor: "#2d2620",
    lineColor: "#7a6e63",
    secondaryColor: "#e2e7fa",
    tertiaryColor: "#f6efe8",
    noteBkgColor: "#fff1c9",
    fontFamily: "ui-sans-serif, system-ui, sans-serif",
  },
  flowchart: { useMaxWidth: false },
  sequence: { useMaxWidth: false },
  state: { useMaxWidth: false },
  class: { useMaxWidth: false },
  er: { useMaxWidth: false },
  gantt: { useMaxWidth: false },
  journey: { useMaxWidth: false },
  pie: { useMaxWidth: false },
};
