import { useEffect, useRef } from "react";
import type { NoteOut } from "./client";

/** The open Notes in `next` that are not in `prev`, but only while the window is hidden. */
export function shouldNotify(prev: Set<number>, next: NoteOut[], hidden: boolean): NoteOut[] {
  if (!hidden) {
    return [];
  }
  return next.filter((note) => note.state === "open" && !prev.has(note.id));
}

function label(kind: NoteOut["kind"]): string {
  const name = kind ?? "note";
  return name.charAt(0).toUpperCase() + name.slice(1);
}

/** Ask for permission on first load, then notify about each new open Note while hidden. */
export function useNotifications(notes: NoteOut[] | undefined): void {
  const seen = useRef<Set<number> | null>(null);

  useEffect(() => {
    void Notification.requestPermission();
  }, []);

  useEffect(() => {
    if (notes === undefined) {
      return;
    }
    if (seen.current !== null && Notification.permission === "granted") {
      for (const note of shouldNotify(seen.current, notes, document.hidden)) {
        const shown = new Notification(`${label(note.kind)}: ${note.title}`);
        shown.onclick = () => {
          window.focus();
          location.hash = `#/inbox/${note.id}`;
        };
      }
    }
    seen.current = new Set(notes.map((note) => note.id));
  }, [notes]);
}
