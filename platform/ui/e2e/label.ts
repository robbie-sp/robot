/** The run's label from VISUAL_LABEL: `before` on the unchanged base, `after` on the change. */
export function label(): "before" | "after" {
  const value = process.env.VISUAL_LABEL ?? "after";
  if (value !== "before" && value !== "after") {
    throw new Error(`VISUAL_LABEL must be "before" or "after", not "${value}"`);
  }
  return value;
}
