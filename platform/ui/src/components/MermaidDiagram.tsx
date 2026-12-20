import { useEffect, useId, useState } from "react";
import { cachedDiagram, dataUrl, diagramState, drawDiagram, type DiagramResult } from "../lib/mermaid";

type State = { kind: "source" } | DiagramResult;

type LineProps = { "data-line-start"?: number; "data-line-end"?: number };

/** One diagram in its three views: the plain source, the drawn image, or the source with the error. */
export function DiagramView({ state, source, ...lines }: { state: State; source: string } & LineProps) {
  if (state.kind === "drawn") {
    return (
      <figure className="diagram" {...lines}>
        <img alt="Diagram" src={dataUrl(state.svg)} />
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
  return <DiagramView state={state} source={source} {...lines} />;
}
