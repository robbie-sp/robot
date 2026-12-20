import { useEffect, useId, useRef, useState } from "react";
import { cachedDiagram, dataUrl, diagramState, drawDiagram, type DiagramResult } from "../lib/mermaid";
import { keyToZoom, zoomIn, zoomOut } from "../lib/zoom";
import { ExpandButton, ExpandedView, useExpand, type Lines } from "./ExpandedView";

type State = { kind: "source" } | DiagramResult;

type LineProps = Lines;

type Expand = ReturnType<typeof useExpand>;

/** The drawn image full screen: fitted to the screen, zoomed in steps, panned by scrolling or dragging. */
function ExpandedDiagram({ url, lines, onClose }: { url: string; lines: LineProps; onClose: () => void }) {
  const [scale, setScale] = useState<number | undefined>(undefined);
  const [natural, setNatural] = useState<number | undefined>(undefined);
  const area = useRef<HTMLDivElement>(null);
  const drag = useRef<{ x: number; y: number; left: number; top: number } | null>(null);
  const act = (action: "in" | "out" | "fit") => setScale((level) => (action === "fit" ? undefined : action === "in" ? zoomIn(level) : zoomOut(level)));
  const sized = scale !== undefined && natural !== undefined;
  return (
    <ExpandedView
      title="Diagram"
      lines={lines}
      onClose={onClose}
      onKeyDown={(key) => {
        const action = keyToZoom(key);
        if (action !== undefined) {
          act(action);
        }
      }}
      toolbar={
        <>
          <button type="button" className="btn sm ghost" aria-label="Zoom out" onClick={() => act("out")}>
            −
          </button>
          <span className="zoom-level">{scale === undefined ? "Fit" : `${Math.round(scale * 100)}%`}</span>
          <button type="button" className="btn sm ghost" aria-label="Zoom in" onClick={() => act("in")}>
            +
          </button>
          <button type="button" className="btn sm ghost" aria-label="Fit" onClick={() => act("fit")}>
            Fit
          </button>
        </>
      }
    >
      <div
        className={sized ? "expanded-body pan zoomed" : "expanded-body pan"}
        ref={area}
        onPointerDown={(event) => {
          const el = area.current;
          if (el !== null) {
            drag.current = { x: event.clientX, y: event.clientY, left: el.scrollLeft, top: el.scrollTop };
            el.setPointerCapture(event.pointerId);
          }
        }}
        onPointerMove={(event) => {
          const el = area.current;
          const start = drag.current;
          if (el !== null && start !== null) {
            el.scrollLeft = start.left - (event.clientX - start.x);
            el.scrollTop = start.top - (event.clientY - start.y);
          }
        }}
        onPointerUp={() => {
          drag.current = null;
        }}
        onPointerCancel={() => {
          drag.current = null;
        }}
      >
        <img
          alt="Diagram"
          src={url}
          style={sized ? { width: natural * scale } : undefined}
          onLoad={(event) => setNatural(event.currentTarget.naturalWidth || event.currentTarget.getBoundingClientRect().width || undefined)}
        />
      </div>
    </ExpandedView>
  );
}

/** One diagram in its three views: the plain source, the drawn image, or the source with the error. */
export function DiagramView({ state, source, expand, ...lines }: { state: State; source: string; expand?: Expand } & LineProps) {
  if (state.kind === "drawn") {
    const url = dataUrl(state.svg);
    return (
      <figure className="diagram" {...lines}>
        {expand !== undefined && <ExpandButton what="diagram" onClick={expand.show} buttonRef={expand.button} />}
        <img alt="Diagram" src={url} />
        {expand?.open === true && <ExpandedDiagram url={url} lines={lines} onClose={expand.close} />}
      </figure>
    );
  }
  return (
    <figure className={state.kind === "failed" ? "diagram failed" : "diagram"} {...lines}>
      <pre>
        <code>{source}</code>
      </pre>
      {state.kind === "failed" && <p role="alert">{state.message}</p>}
    </figure>
  );
}

function initialState(source: string): State {
  const svg = cachedDiagram(source);
  return svg === undefined ? { kind: "source" } : { kind: "drawn", svg };
}

/**
 * A Mermaid diagram. It shows its source until Mermaid (loaded on demand) has drawn it; the drawing is state,
 * shown as an image, so React owns every element.
 */
export function MermaidDiagram({ source, ...lines }: { source: string } & LineProps) {
  const expand = useExpand();
  const id = useId().replace(/[^a-zA-Z0-9]/g, "");
  const [current, setCurrent] = useState<{ source: string; state: State }>(() => ({ source, state: initialState(source) }));
  useEffect(() => {
    if (cachedDiagram(source) !== undefined) {
      setCurrent({ source, state: initialState(source) });
      return;
    }
    let live = true;
    setCurrent({ source, state: { kind: "source" } });
    void diagramState(() => drawDiagram(id, source)).then((state) => {
      if (live) {
        setCurrent({ source, state });
      }
    });
    return () => {
      live = false;
    };
  }, [id, source]);
  // A render for new text before the effect runs must not show the previous text's drawing.
  const state = current.source === source ? current.state : initialState(source);
  return <DiagramView state={state} source={source} expand={expand} {...lines} />;
}
