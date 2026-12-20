import rehypeSlug from "rehype-slug";
import remarkGfm from "remark-gfm";
import { rehypeHighlight } from "./highlight";
import { remarkShowHtml } from "./showHtml";
import { remarkSoftBreaks } from "./softBreaks";

/** The plugins `Markdown` renders with; the outline reads the same ones, so its ids cannot drift from the rendered ones. */
export const REMARK_PLUGINS = [remarkGfm, remarkShowHtml];
/** The same, with a single newline shown as a line break, for text typed by the owner. */
export const REMARK_PLUGINS_BREAKS = [...REMARK_PLUGINS, remarkSoftBreaks];
/** Slug first, so heading ids come from the heading text. */
export const REHYPE_PLUGINS = [rehypeSlug, rehypeHighlight];
