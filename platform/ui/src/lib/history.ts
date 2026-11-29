import { parseRoute } from "./route";

export type Nav = { entries: string[]; index: number };

const CAP = 50;
const KEY = "robot.nav";

export function fresh(hash = ""): Nav {
  return { entries: [hash], index: 0 };
}

export function visit(nav: Nav, hash: string): Nav {
  if (hash === nav.entries[nav.index]) return nav;
  let entries = [...nav.entries.slice(0, nav.index + 1), hash];
  if (entries.length > CAP) entries = entries.slice(entries.length - CAP);
  return { entries, index: entries.length - 1 };
}

export function jump(nav: Nav, i: number): Nav {
  const index = Math.max(0, Math.min(nav.entries.length - 1, i));
  return { entries: nav.entries, index };
}

export const canBack = (nav: Nav) => nav.index > 0;
export const canForward = (nav: Nav) => nav.index < nav.entries.length - 1;

export function recent(nav: Nav, n: number): { hash: string; index: number }[] {
  return nav.entries
    .map((hash, index) => ({ hash, index }))
    .reverse()
    .slice(0, n);
}

export function label(hash: string): string {
  const { page, id } = parseRoute(hash);
  const word = { inbox: "Inbox", projects: "Project", tasks: "Task" }[page];
  const noteId = page === "inbox" && id !== undefined && !Number.isNaN(id);
  if (noteId) return `Note ${id}`;
  if (id === undefined || Number.isNaN(id)) return page === "projects" ? "Projects" : page === "tasks" ? "Tasks" : "Inbox";
  return `${word} ${id}`;
}

export function load(hash = ""): Nav {
  try {
    const raw = JSON.parse(sessionStorage.getItem(KEY) ?? "null") as Nav | null;
    if (
      raw !== null &&
      Array.isArray(raw.entries) &&
      raw.entries.length > 0 &&
      raw.entries.every((e) => typeof e === "string") &&
      Number.isInteger(raw.index) &&
      raw.index >= 0 &&
      raw.index < raw.entries.length
    ) {
      return visit(raw, hash);
    }
  } catch {
    // missing, corrupt or unavailable storage
  }
  return fresh(hash);
}

export function save(nav: Nav): void {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(nav));
  } catch {
    // storage unavailable
  }
}
