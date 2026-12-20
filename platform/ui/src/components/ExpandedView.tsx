import { useEffect, useRef, useState, type ReactNode, type RefObject } from "react";

export type Lines = { "data-line-start"?: number; "data-line-end"?: number };

/** Open state of an expanded block, and the button that opened it, which gets focus back on close. */
export function useExpand(): { open: boolean; show: () => void; close: () => void; button: RefObject<HTMLButtonElement | null> } {
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  // Focus goes back only once the dialog has gone: the button is inert while the modal is open.
  useEffect(() => {
    if (wasOpen.current && !open) {
      button.current?.focus();
    }
    wasOpen.current = open;
  }, [open]);
  return { open, show: () => setOpen(true), close: () => setOpen(false), button };
}

/** The always-visible control that opens a block full screen. */
export function ExpandButton({ what, onClick, buttonRef }: { what: "table" | "diagram"; onClick: () => void; buttonRef: RefObject<HTMLButtonElement | null> }) {
  return (
    <button type="button" className="expand" aria-label={`Expand ${what}`} onClick={onClick} ref={buttonRef}>
      Expand
    </button>
  );
}

/**
 * A modal, full-screen view of a block: a native dialog, so the browser supplies the top layer, Escape, an inert page and a focus trap.
 * The dialog carries the block's source line range; render it only while open.
 */
export function ExpandedView({ title, lines, onClose, toolbar, onKeyDown, children }: {
  title: string;
  lines: Lines;
  onClose: () => void;
  toolbar?: ReactNode;
  onKeyDown?: (key: string) => void;
  children: ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current;
    if (element !== null && !element.open) {
      element.showModal();
    }
    return () => {
      if (element?.open) {
        element.close();
      }
    };
  }, []);
  return (
    <dialog
      ref={dialog}
      className="expanded"
      aria-label={title}
      {...lines}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onKeyDown={onKeyDown === undefined ? undefined : (event) => onKeyDown(event.key)}
    >
      <header>
        <strong>{title}</strong>
        <span className="expanded-tools">{toolbar}</span>
        <button type="button" className="btn sm ghost" onClick={onClose}>
          Close
        </button>
      </header>
      {children}
    </dialog>
  );
}
