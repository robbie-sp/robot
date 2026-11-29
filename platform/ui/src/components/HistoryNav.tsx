import { useEffect, useRef, useState } from "react";
import { canBack, canForward, label, type Nav, recent } from "../lib/history";

interface Props {
  nav: Nav;
  onBack: () => void;
  onForward: () => void;
  onGo: (index: number) => void;
  initialOpen?: boolean;
}

export function HistoryNav({ nav, onBack, onForward, onGo, initialOpen = false }: Props) {
  const [open, setOpen] = useState(initialOpen);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    const onDown = (e: MouseEvent) => {
      if (ref.current !== null && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onDown);
    };
  }, [open]);

  const hasHistory = nav.entries.length > 1;
  return (
    <div className="hnav" ref={ref}>
      <button className="ri" title="Back" aria-label="Back" disabled={!canBack(nav)} onClick={onBack}>
        ‹
      </button>
      <button className="ri" title="Forward" aria-label="Forward" disabled={!canForward(nav)} onClick={onForward}>
        ›
      </button>
      <button
        className="ri"
        title="History"
        aria-label="History"
        disabled={!hasHistory}
        onClick={() => setOpen(!open)}
      >
        ▾
      </button>
      {open && hasHistory && (
        <ul className="hmenu">
          {recent(nav, 10).map(({ hash, index }) => (
            <li key={index}>
              <button
                className={`ri ${index === nav.index ? "on" : ""}`}
                aria-current={index === nav.index ? "page" : undefined}
                onClick={() => {
                  setOpen(false);
                  onGo(index);
                }}
              >
                {label(hash)}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
