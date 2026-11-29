export interface Route {
  page: "inbox" | "projects" | "tasks";
  id: number | undefined;
}

export function parseRoute(hash: string): Route {
  const [page, id] = hash.replace(/^#\/?/, "").split("/");
  const known = page === "projects" || page === "tasks" ? page : "inbox";
  return { page: known, id: id === undefined || id === "" ? undefined : Number(id) };
}
