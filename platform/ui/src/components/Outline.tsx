import { type RefObject, useEffect, useState } from "react";
import type { OutlineEntry } from "../lib/outline";

/** The width from which the outline is a side column; `styles.css` has the same number in its media query. */
export const WIDE_PX = 1100;

const WIDE = `(min-width: ${WIDE_PX}px)`;

/** Whether the viewport is wide enough for the side column. False where `matchMedia` is missing. */
export function useWideViewport(): boolean {
  const [wide, setWide] = useState(() => typeof matchMedia === "function" && matchMedia(WIDE).matches);
  useEffect(() => {
    if (typeof matchMedia !== "function") {
      return;
    }
    const query = matchMedia(WIDE);
    const update = () => setWide(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return wide;
}

/** Scrolls the heading with `id` inside `container` into view and focuses it. Does nothing if it is not there. */
export function go(container: HTMLElement | null, id: string): void {
  const heading = container?.querySelector<HTMLElement>(`[id="${CSS.escape(id)}"]`);
  if (!heading) {
    return;
  }
  const reduced = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  heading.scrollIntoView({ block: "start", behavior: reduced ? "auto" : "smooth" });
  heading.setAttribute("tabindex", "-1");
  heading.focus({ preventScroll: true });
}

/** The headings of a document as buttons that scroll to them inside `container`. Shown for two or more headings. */
export function Outline({ entries, container }: { entries: OutlineEntry[]; container: RefObject<HTMLElement | null> }) {
  const wide = useWideViewport();
  if (entries.length < 2) {
    return null;
  }
  const base = Math.min(...entries.map((entry) => entry.level));
  return (
    <details className="outline" open={wide || undefined}>
      <summary>Outline</summary>
      <ul>
        {entries.map((entry) => (
          <li key={entry.id} style={{ paddingLeft: (entry.level - base) * 12 }}>
            <button type="button" onClick={() => go(container.current, entry.id)}>
              {entry.text}
            </button>
          </li>
        ))}
      </ul>
    </details>
  );
}
