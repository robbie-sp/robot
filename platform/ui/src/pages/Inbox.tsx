import { NoteDetail } from "../components/NoteDetail";
import { Pill } from "../components/Pill";
import type { NoteOut } from "../client";
import { groupNotes } from "../lib/group";

const SHOWN_PER_GROUP = 20;

function Card({ note, selected }: { note: NoteOut; selected: boolean }) {
  return (
    <a className={`card ${selected ? "on" : ""} ${note.state === "open" ? "" : "dim"}`} href={`#/inbox/${note.id}`}>
      <div className="t">
        {note.kind !== null && <Pill value={note.kind} />}
        <span>{note.title}</span>
      </div>
      <div className="s">
        <span className="tag">{note.app}</span>
        {note.project_title !== null && (
          <span className="tag proj" title={note.project_title}>
            {note.project_title}
          </span>
        )}
        {note.state !== "open" && <Pill value={note.state} />}
      </div>
    </a>
  );
}

function Group({ title, notes, selectedId }: { title: string; notes: NoteOut[]; selectedId: number | undefined }) {
  if (notes.length === 0) {
    return null;
  }
  return (
    <>
      <div className="lg">{title}</div>
      {notes.map((note) => (
        <Card key={note.id} note={note} selected={note.id === selectedId} />
      ))}
    </>
  );
}

export function Inbox({ notes, id }: { notes: NoteOut[]; id: number | undefined }) {
  const { needsYou, forInformation } = groupNotes(notes.filter((n) => n.state === "open"));
  const newestFirst = [...notes].sort((a, b) => b.id - a.id);
  const raisedByYou = newestFirst.filter((n) => n.kind === null).slice(0, SHOWN_PER_GROUP);
  const closed = newestFirst.filter((n) => n.kind !== null && n.state !== "open").slice(0, SHOWN_PER_GROUP);
  const selected = id === undefined ? needsYou[0] : notes.find((n) => n.id === id);
  const isEmpty = needsYou.length + forInformation.length + raisedByYou.length + closed.length === 0;

  return (
    <div className="view">
      <div className="list">
        <div className="lh">
          <h2>Inbox</h2>
        </div>
        <div className="ls">
          {isEmpty && <div className="empty">Nothing here yet</div>}
          <Group title="Needs you" notes={needsYou} selectedId={selected?.id} />
          <Group title="For information" notes={forInformation} selectedId={selected?.id} />
          <Group title="Raised by you" notes={raisedByYou} selectedId={selected?.id} />
          <Group title="Answered" notes={closed} selectedId={selected?.id} />
        </div>
      </div>
      {selected === undefined ? <div className="det empty">Select a Note</div> : <NoteDetail note={selected} />}
    </div>
  );
}
