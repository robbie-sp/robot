import { type ComponentProps, createContext, type ReactNode, useContext } from "react";
import ReactMarkdown, { type Components, defaultUrlTransform, type ExtraProps } from "react-markdown";
import type { Repository } from "../client";
import { textOf } from "../lib/hastText";
import { resolveLink } from "../lib/links";
import { REHYPE_PLUGINS, REMARK_PLUGINS, REMARK_PLUGINS_BREAKS } from "../lib/markdownPlugins";
import { isPublishedScreenshot } from "../lib/publishedScreenshot";
import { ExpandButton, ExpandedView, useExpand } from "./ExpandedView";
import { MermaidDiagram } from "./MermaidDiagram";

type Props<Tag extends keyof React.JSX.IntrinsicElements> = ComponentProps<Tag> & ExtraProps;

/** The source line range of a block, as attributes. Set while rendering; nothing touches the DOM later. */
function lineProps(node: ExtraProps["node"]): Record<string, number> {
  const position = node?.position;
  return position === undefined ? {} : { "data-line-start": position.start.line, "data-line-end": position.end.line };
}

function block<Tag extends "p" | "h1" | "h2" | "h3" | "h4" | "h5" | "h6" | "ul" | "ol" | "blockquote">(
  Tag: Tag,
) {
  return function Block({ node, ...rest }: Props<Tag>) {
    const Element = Tag as React.ElementType;
    return <Element {...rest} {...lineProps(node)} />;
  };
}

function Pre({ node, ...rest }: Props<"pre">) {
  const code = node?.children[0];
  if (code?.type === "element" && code.tagName === "code") {
    const classes = (Array.isArray(code.properties.className) ? code.properties.className : []).map((c) => String(c).toLowerCase());
    if (classes.includes("language-mermaid")) {
      return <MermaidDiagram source={textOf(code).replace(/\n$/, "")} {...lineProps(node)} />;
    }
  }
  return <pre {...rest} {...lineProps(node)} />;
}

function Table({ node, ...rest }: Props<"table">) {
  const expand = useExpand();
  return (
    <div className="tablewrap">
      <ExpandButton what="table" onClick={expand.show} buttonRef={expand.button} />
      <div className="tablescroll">
        <table {...rest} {...lineProps(node)} />
      </div>
      {expand.open && (
        <ExpandedView title="Table" lines={lineProps(node)} onClose={expand.close}>
          <div className="expanded-body">
            <table {...rest} />
          </div>
        </ExpandedView>
      )}
    </div>
  );
}

const RepositoryContext = createContext<Repository | undefined>(undefined);

function Link({ node: _node, href, children, ...rest }: Props<"a">): ReactNode {
  const repository = useContext(RepositoryContext);
  const resolved = href === undefined ? null : resolveLink(href, repository);
  if (resolved === null) {
    return children;
  }
  return (
    <a {...rest} href={resolved.href} {...(resolved.external ? { target: "_blank", rel: "noopener noreferrer" } : {})}>
      {children}
    </a>
  );
}

/** A published screenshot of the repository as an image; any other image as its alt text and address, so that it requests nothing. */
function Image({ node: _node, src, alt, ...rest }: Props<"img">): ReactNode {
  const repository = useContext(RepositoryContext);
  if (src !== undefined && repository !== undefined && isPublishedScreenshot(src, repository)) {
    return <img {...rest} src={src} alt={alt} />;
  }
  return alt ? `${alt} (${src})` : src;
}

/** An image's address reaches `Image` whole, for it to judge and show; every other address is made safe. */
function urlTransform(url: string, key: string): string {
  return key === "src" ? url : defaultUrlTransform(url);
}

/** Built once: a component made inside a render is a new type each time and React remounts it. */
const COMPONENTS: Components = {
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
  pre: Pre,
  table: Table,
  a: Link,
  img: Image,
};

/**
 * Markdown as formatted, safe React elements: GitHub Flavoured Markdown, raw HTML shown as source text,
 * fenced code syntax highlighted, a single newline a line break when `breaks` is set, relative links resolved to files in `repository`, only its published screenshots loaded as images, and every block carrying its source line range.
 */
export function Markdown({ children, repository, breaks = false }: { children: string; repository?: Repository; breaks?: boolean }) {
  return (
    <RepositoryContext.Provider value={repository}>
      <ReactMarkdown
        remarkPlugins={breaks ? REMARK_PLUGINS_BREAKS : REMARK_PLUGINS}
        rehypePlugins={REHYPE_PLUGINS}
        components={COMPONENTS}
        urlTransform={urlTransform}
      >
        {children}
      </ReactMarkdown>
    </RepositoryContext.Provider>
  );
}
