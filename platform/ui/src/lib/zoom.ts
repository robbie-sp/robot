/** Zoom levels of an expanded diagram, as fractions of its natural size. */
export const LEVELS = [0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4];

/** The next level up. From Fit (`undefined`) the first step is 100%. */
export function zoomIn(level: number | undefined): number {
  return level === undefined ? 1 : (LEVELS.find((l) => l > level) ?? 4);
}

/** The next level down. From Fit (`undefined`) the first step is 50%. */
export function zoomOut(level: number | undefined): number {
  return level === undefined ? 0.5 : ([...LEVELS].reverse().find((l) => l < level) ?? 0.25);
}

/** What a key asks of the zoom, if anything. */
export function keyToZoom(key: string): "in" | "out" | "fit" | undefined {
  if (key === "+" || key === "=") {
    return "in";
  }
  if (key === "-") {
    return "out";
  }
  return key === "0" ? "fit" : undefined;
}
