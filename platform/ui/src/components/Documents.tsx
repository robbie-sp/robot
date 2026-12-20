import { useEffect, useMemo, useRef, useState } from "react";
import { type DocumentOut, type Repository, getText, useLiveQuery, useRepository } from "../client";
import { outlineOf } from "../lib/outline";
import { Markdown } from "./Markdown";
import { Outline } from "./Outline";
import { Pill } from "./Pill";

/** The versions of a Project's documents, each a row; the selected one is highlighted. */
export function DocumentList({
  documents,
  selected,
  onSelect,
}: {
  documents: DocumentOut[];
  selected: number | null;
  onSelect: (id: number) => void;
}) {
  return (
    <table className="t">
      <tbody>
        {documents.map((document) => (
          <tr key={document.id} className={`cl ${document.id === selected ? "on" : ""}`} onClick={() => onSelect(document.id)}>
            <td className="mono">{document.kind}</td>
            <td className="sub">{document.task_id === null ? "Project" : `Task ${document.task_id}`}</td>
            <td>v{document.version}</td>
            <td>
              <Pill value={document.state} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** The documents and, below them, the selected version as markdown. */
export function DocumentsView({
  documents,
  selected,
  text,
  repository,
  onSelect,
}: {
  documents: DocumentOut[];
  selected: number | null;
  text: string | undefined;
  repository?: Repository;
  onSelect: (id: number) => void;
}) {
  const entries = useMemo(() => outlineOf(text ?? ""), [text]);
  const prose = useRef<HTMLDivElement>(null);
  return (
    <>
      <DocumentList documents={documents} selected={selected} onSelect={onSelect} />
      {selected !== null && (
        <div className="reader">
          <Outline entries={entries} container={prose} />
          <div className="prose" ref={prose}>
            {text === undefined ? "Loading…" : <Markdown repository={repository}>{text}</Markdown>}
          </div>
        </div>
      )}
    </>
  );
}

/**
 * A Project's working documents, or those of one of its Tasks when `taskId` is given.
 *
 * An app that keeps no documents answers 404, and then nothing is shown.
 */
export function Documents({ projectId, taskId }: { projectId: number; taskId?: number }) {
  const { data } = useLiveQuery<DocumentOut[]>(`/api/projects/${projectId}/documents`);
  const [selected, setSelected] = useState<number | null>(null);
  const [text, setText] = useState<string | undefined>(undefined);
  const repository = useRepository();

  useEffect(() => {
    setText(undefined);
    if (selected === null) {
      return;
    }
    let current = true;
    getText(`/api/projects/${projectId}/documents/${selected}`).then(
      (markdown) => current && setText(markdown),
      (error: unknown) => current && setText(`Could not load the document: ${String(error)}`),
    );
    return () => {
      current = false;
    };
  }, [projectId, selected]);

  const shown = (data ?? []).filter((document) => taskId === undefined || document.task_id === taskId);
  if (shown.length === 0) {
    return null;
  }
  return (
    <>
      <h3>Documents</h3>
      <DocumentsView documents={shown} selected={selected} text={text} repository={repository} onSelect={setSelected} />
    </>
  );
}
