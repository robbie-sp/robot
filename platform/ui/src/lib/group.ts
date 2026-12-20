import type { NoteOut } from "../client";

const NEEDS_YOU_KINDS: ReadonlyArray<NoteOut["kind"]> = ["review", "question", "decide"];

/** Split open Notes for the Inbox, newest first. Owner-raised Notes (kind null) are left out. */
export function groupNotes(notes: NoteOut[]): { needsYou: NoteOut[]; forInformation: NoteOut[] } {
  const newestFirst = [...notes].sort((a, b) => b.id - a.id);
  return {
    needsYou: newestFirst.filter((n) => NEEDS_YOU_KINDS.includes(n.kind)),
    forInformation: newestFirst.filter((n) => n.kind === "info"),
  };
}
