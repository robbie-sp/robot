import { useState } from "react";
import { ApiError, type NoteOut, post, useRepository } from "../client";
import { CreateTask } from "./CreateTask";
import { Markdown } from "./Markdown";
import { Pill } from "./Pill";

function answerError(error: unknown): string {
  if (error instanceof ApiError && error.status === 409) {
    return "This note was cleared";
  }
  return error instanceof Error ? error.message : String(error);
}

function Responses({ note }: { note: NoteOut }) {
  const [textFor, setTextFor] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function answer(response: string, answerText?: string) {
    setBusy(true);
    setError(null);
    try {
      await post<NoteOut>(`/api/notes/${note.id}/answer`, { response, text: answerText });
      setTextFor(null);
      setText("");
    } catch (caught) {
      setError(answerError(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="acts">
        {note.responses.map((response) => (
          <button
            key={response.id}
            className={`btn ${textFor === response.id ? "p" : ""}`}
            disabled={busy}
            onClick={() => (response.takes_text ? setTextFor(response.id) : void answer(response.id))}
          >
            {response.label}
          </button>
        ))}
      </div>
      {textFor !== null && (
        <div className="box">
          <textarea
            className="input"
            rows={4}
            autoFocus
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <div className="acts">
            <button className="btn p" disabled={busy || text.trim() === ""} onClick={() => void answer(textFor, text)}>
              Submit
            </button>
          </div>
        </div>
      )}
      {error !== null && <div className="err">{error}</div>}
    </>
  );
}

function Outcome({ note }: { note: NoteOut }) {
  const label = note.responses.find((r) => r.id === note.answer?.response)?.label ?? note.answer?.response;
  return (
    <div className="box sunk">
      {note.kind === null && (
        <strong>{note.state === "open" ? "Raised by you, waiting for the Manager" : "Raised by you"}</strong>
      )}
      {note.kind !== null && note.state === "answered" && note.answer !== null && (
        <div>
          <strong>Answered:</strong> {label}
          {note.answer.text !== null && <div className="quote">{note.answer.text}</div>}
        </div>
      )}
      {note.kind !== null && note.state === "cleared" && <strong>This note was cleared</strong>}
      {note.link !== null && (
        <div>
          <a className="ext" href={note.link}>
            See what it started
          </a>
        </div>
      )}
    </div>
  );
}

function Provenance({ provenance }: { provenance: NoteOut["provenance"] }) {
  const entries = Object.entries(provenance);
  if (entries.length === 0) {
    return null;
  }
  return (
    <>
      <h3>Provenance</h3>
      <div className="prov">
        {entries.map(([label, value]) => (
          <div key={label}>
            <span className="sub">{label}</span>
            {/^https?:\/\//.test(value) ? (
              <a className="ext" href={value} target="_blank" rel="noreferrer">
                {value}
              </a>
            ) : (
              <span>{value}</span>
            )}
          </div>
        ))}
      </div>
    </>
  );
}

export function NoteDetail({ note }: { note: NoteOut }) {
  const [making, setMaking] = useState(false);
  const repository = useRepository();
  return (
    <div className="det">
      <div className="meta">
        {note.kind !== null && <Pill value={note.kind} />}
        <Pill value={note.state} />
        <span className="tag">{note.app}</span>
        <span>from {note.raised_by}</span>
        {note.project_id !== null && (
          <a className="ext" href={`#/projects/${note.project_id}`}>
            Project: {note.project_title}
          </a>
        )}
        {note.task_id !== null && (
          <a className="ext" href={`#/tasks/${note.task_id}`}>
            Task: {note.task_title}
          </a>
        )}
      </div>
      <h1>{note.title}</h1>
      <div className="prose">
        <Markdown repository={repository}>{note.body_md}</Markdown>
      </div>
      <Provenance provenance={note.provenance} />
      {note.state === "open" && note.kind !== null ? <Responses key={note.id} note={note} /> : <Outcome note={note} />}
      <div className="acts">
        <button className="btn" onClick={() => setMaking(true)}>
          Make a Task
        </button>
      </div>
      {making && (
        <CreateTask
          initial={{
            app: note.app,
            projectId: note.project_id,
            title: note.title,
            description: note.body_md,
          }}
          onClose={() => setMaking(false)}
        />
      )}
    </div>
  );
}
