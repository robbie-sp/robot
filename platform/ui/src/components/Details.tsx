import type { Detail } from "../client";

/** An app's details about a Project or Task: a link when it has a url, else a tag. */
export function Details({ details }: { details: Detail[] }) {
  return (
    <>
      {details.map((detail) =>
        detail.url ? (
          <a key={detail.label} className="ext" href={detail.url} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()}>
            {detail.label} {detail.value}
          </a>
        ) : (
          <span key={detail.label} className="tag" title={detail.label}>
            {detail.value}
          </span>
        ),
      )}
    </>
  );
}
