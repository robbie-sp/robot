import type { HealthOut } from "../client";

/** The banner text for subscribers that stopped, or null while all run. */
export function stoppedBanner(health: HealthOut | undefined): string | null {
  const stopped = Object.entries(health?.stopped ?? {});
  if (stopped.length === 0) {
    return null;
  }
  return `Stopped until Core restarts: ${stopped.map(([name, error]) => `${name} (${error})`).join("; ")}`;
}
