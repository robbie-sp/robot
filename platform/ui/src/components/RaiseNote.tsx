import { useState } from "react";
import { type ConfigOut, type NoteOut, type ProjectOut, post, useLiveQuery } from "../client";

const NEW_PROJECT = "new";

/** Raise a Note for a new Project (repo) or about an active Project. */
export function RaiseNote({ projectId, onClose }: { projectId?: number; onClose: () => void }) {
  const config = useLiveQuery<ConfigOut>("/api/config");
  const projects = useLiveQuery<ProjectOut[]>("/api/projects");
  const [target, setTarget] = useState(projectId === undefined ? NEW_PROJECT : String(projectId));
  const [repo, setRepo] = useState<string | undefined>(undefined);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const repos = config.data?.repos ?? [];
  const activeProjects = (projects.data ?? []).filter((p) => p.state === "active");

  async function submit() {
    setBusy(true);
    setError(null);
    const body =
      target === NEW_PROJECT
        ? { text, repo: repo ?? repos[0] }
        : { text, project_id: Number(target) };
    try {
      const note = await post<NoteOut>("/api/notes", body);
      onClose();
      location.hash = `#/inbox/${note.id}`;
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
      setBusy(false);
    }
  }

  return (
    <div className="ov" onClick={(event) => event.target === event.currentTarget && onClose()}>
      <div className="modal">
        <div className="mh">Raise a note</div>
        <div className="mb">
          <textarea
            className="input"
            rows={6}
            autoFocus
            placeholder="What do you want done?"
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <div className="row" style={{ marginTop: 12 }}>
            <select
              className="input"
              value={target}
              disabled={projectId !== undefined}
              onChange={(event) => setTarget(event.target.value)}
            >
              <option value={NEW_PROJECT}>New Project</option>
              {activeProjects.map((p) => (
                <option key={p.id} value={p.id}>
                  About: {p.title}
                </option>
              ))}
            </select>
            {target === NEW_PROJECT && (
              <select className="input" value={repo ?? repos[0] ?? ""} onChange={(event) => setRepo(event.target.value)}>
                {repos.map((r) => (
                  <option key={r}>{r}</option>
                ))}
              </select>
            )}
            <span className="sp" />
            <button className="btn ghost" onClick={onClose}>
              Cancel
            </button>
            <button className="btn p" disabled={busy || text.trim() === ""} onClick={() => void submit()}>
              Raise
            </button>
          </div>
          {error !== null && <div className="err">{error}</div>}
        </div>
      </div>
    </div>
  );
}
