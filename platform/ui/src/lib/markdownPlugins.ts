import rehypeSlug from "rehype-slug";
import remarkGfm from "remark-gfm";
import { rehypeHighlight } from "./highlight";
import { remarkShowHtml } from "./showHtml";

/** The plugins `Markdown` renders with; the outline reads the same ones, so its ids cannot drift from the rendered ones. */
export const REMARK_PLUGINS = [remarkGfm, remarkShowHtml];
/** Slug first, so heading ids come from the heading text. */
export const REHYPE_PLUGINS = [rehypeSlug, rehypeHighlight];
