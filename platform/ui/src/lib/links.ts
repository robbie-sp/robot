import type { Repository } from "../client";

export type ResolvedLink = { href: string; external: boolean };

const SCHEME = /^[a-z][a-z0-9+.-]*:/i;
const KEPT_SCHEMES = ["http:", "https:", "mailto:"];

/** The path below the repository root, or null when it climbs out of it. */
function insideRoot(path: string): string | null {
  const segments: string[] = [];
  for (const segment of path.split("/")) {
    if (segment === "..") {
      return null;
    }
    if (segment !== "" && segment !== ".") {
      segments.push(segment);
    }
  }
  return segments.length === 0 ? null : segments.map((s) => encodeURIComponent(decodeURIComponent(s))).join("/");
}

/**
 * Where a markdown link goes, or null when it must not be a link.
 *
 * `#anchors` stay on the page; http, https and mailto are kept; any other scheme is dropped. A relative
 * path is a file in the repository, opened on GitHub at the repository's ref; without a repository it is dropped.
 */
export function resolveLink(href: string, repository: Repository | undefined): ResolvedLink | null {
  if (href.startsWith("#")) {
    return { href, external: false };
  }
  const scheme = SCHEME.exec(href);
  if (scheme !== null) {
    return KEPT_SCHEMES.includes(scheme[0].toLowerCase()) ? { href, external: true } : null;
  }
  if (repository === undefined || href.startsWith("//")) {
    return null;
  }
  const hash = href.indexOf("#");
  const fragment = hash === -1 ? "" : href.slice(hash);
  const path = hash === -1 ? href : href.slice(0, hash);
  let resolved: string | null;
  try {
    resolved = insideRoot(path);
  } catch {
    return null;
  }
  if (resolved === null) {
    return null;
  }
  return { href: `${repository.url}/blob/${repository.ref}/${resolved}${fragment}`, external: true };
}
