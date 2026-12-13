import type { ComponentProps, ReactNode } from "react";
import ReactMarkdown, { type Components, type ExtraProps } from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Repository } from "../client";
import { rehypeHighlight } from "../lib/highlight";
import { resolveLink } from "../lib/links";
import { remarkShowHtml } from "../lib/showHtml";

type Props<Tag extends keyof React.JSX.IntrinsicElements> = ComponentProps<Tag> & ExtraProps;

/** The source line range of a block, as attributes. Set while rendering; nothing touches the DOM later. */
function lineProps(node: ExtraProps["node"]): Record<string, number> {
  const position = node?.position;
  return position === undefined ? {} : { "data-line-start": position.start.line, "data-line-end": position.end.line };
}

function block<Tag extends "p" | "h1" | "h2" | "h3" | "h4" | "h5" | "h6" | "ul" | "ol" | "blockquote" | "pre">(
  Tag: Tag,
) {
  return function Block({ node, ...rest }: Props<Tag>) {
    const Element = Tag as React.ElementType;
    return <Element {...rest} {...lineProps(node)} />;
  };
}

function Table({ node, ...rest }: Props<"table">) {
  return (
    <div className="tablewrap">
      <table {...rest} {...lineProps(node)} />
    </div>
  );
}

function link(repository: Repository | undefined) {
  return function Link({ node: _node, href, children, ...rest }: Props<"a">): ReactNode {
    const resolved = href === undefined ? null : resolveLink(href, repository);
    if (resolved === null) {
      return children;
    }
    return (
      <a {...rest} href={resolved.href} {...(resolved.external ? { target: "_blank", rel: "noopener noreferrer" } : {})}>
        {children}
      </a>
    );
  };
}

const REMARK_PLUGINS = [remarkGfm, remarkShowHtml];
const REHYPE_PLUGINS = [rehypeHighlight];

/**
 * Markdown as formatted, safe React elements: GitHub Flavoured Markdown, raw HTML shown as source text,
 * fenced code syntax highlighted, relative links resolved to files in `repository`, and every block carrying its source line range.
 */
export function Markdown({ children, repository }: { children: string; repository?: Repository }) {
  const components: Components = {
    p: block("p"),
    h1: block("h1"),
    h2: block("h2"),
    h3: block("h3"),
    h4: block("h4"),
    h5: block("h5"),
    h6: block("h6"),
    ul: block("ul"),
    ol: block("ol"),
    blockquote: block("blockquote"),
    pre: block("pre"),
    table: Table,
    a: link(repository),
  };
  return (
    <ReactMarkdown remarkPlugins={REMARK_PLUGINS} rehypePlugins={REHYPE_PLUGINS} components={components}>
      {children}
    </ReactMarkdown>
  );
}
