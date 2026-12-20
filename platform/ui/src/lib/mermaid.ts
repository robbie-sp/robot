type Renderer = (id: string, source: string) => Promise<string>;

/** The outcome of drawing: an SVG string, or the message of why not. Never a rejection. */
export type DiagramResult = { kind: "drawn"; svg: string } | { kind: "failed"; message: string };

let renderer: Promise<Renderer> | undefined;
const drawn = new Map<string, string>();

/** Mermaid, fetched by this one dynamic import on the first diagram and initialised once. A failed fetch is forgotten so a later diagram retries. */
function loadRenderer(): Promise<Renderer> {
  // The theme is loaded with the library, so neither is in the main bundle.
  renderer ??= Promise.all([import("mermaid"), import("./mermaidTheme")]).then(
    ([{ default: mermaid }, { MERMAID_CONFIG }]) => {
      mermaid.initialize(MERMAID_CONFIG);
      return async (id, source) => (await mermaid.render(id, source)).svg;
    },
    (error: unknown) => {
      renderer = undefined;
      throw error;
    },
  );
  return renderer;
}

/** The SVG already drawn for `source` this session, if any. */
export function cachedDiagram(source: string): string | undefined {
  return drawn.get(source);
}

/** Draw `source` to an SVG string, loading Mermaid on first use. `id` must be unique per drawing in flight. */
export async function drawDiagram(id: string, source: string): Promise<string> {
  const known = drawn.get(source);
  if (known !== undefined) {
    return known;
  }
  const render = await loadRenderer();
  try {
    const svg = await render(id, source);
    drawn.set(source, svg);
    return svg;
  } finally {
    // Mermaid may leave its temporary element behind when it fails.
    document.getElementById(`d${id}`)?.remove();
  }
}

/** An SVG as an image URL. An `<img>` runs no script and has no access to the page. */
export function dataUrl(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

export function errorText(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

/** Await a drawing and fold a failure into the result. */
export async function diagramState(draw: () => Promise<string>): Promise<DiagramResult> {
  try {
    return { kind: "drawn", svg: await draw() };
  } catch (error) {
    return { kind: "failed", message: errorText(error) };
  }
}
