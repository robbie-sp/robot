import { useEffect, useMemo, useState } from "react";
import { type HealthOut, type NoteOut, post, useLiveQuery } from "./client";
import { RaiseNote } from "./components/RaiseNote";
import { drainingBanner, type StoppedSubscriber, stoppedSubscribers, sweepFailingBanner } from "./lib/health";
import { useNotifications } from "./notify";
import { Inbox } from "./pages/Inbox";
import { Projects } from "./pages/Projects";
import { Task } from "./pages/Task";
import { Tasks } from "./pages/Tasks";

interface Route {
  page: "inbox" | "projects" | "tasks";
  id: number | undefined;
}

function parseRoute(hash: string): Route {
  const [page, id] = hash.replace(/^#\/?/, "").split("/");
  const known = page === "projects" || page === "tasks" ? page : "inbox";
  return { page: known, id: id === undefined || id === "" ? undefined : Number(id) };
}

function useRoute(): Route {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const onChange = () => setHash(location.hash);
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return parseRoute(hash);
}

function Rail({ route, openCount, onRaise }: { route: Route; openCount: number; onRaise: () => void }) {
  const [toast, setToast] = useState<string | null>(null);
  const item = (page: Route["page"], label: string, count?: number) => (
    <a className={`ri ${route.page === page ? "on" : ""}`} href={`#/${page}`}>
      {label}
      {count !== undefined && <span className="c">{count}</span>}
    </a>
  );

  async function sweep() {
    try {
      await post("/api/sources/github/sweep");
      setToast("Checking GitHub");
    } catch (caught) {
      setToast(caught instanceof Error ? caught.message : String(caught));
    }
    window.setTimeout(() => setToast(null), 2200);
  }

  return (
    <nav className="rail">
      <div className="logo">robot</div>
      {item("inbox", "Inbox", openCount)}
      {item("projects", "Projects")}
      {item("tasks", "Tasks")}
      <div className="rl">Actions</div>
      <button className="ri" onClick={onRaise}>
        + Raise note
      </button>
      <button className="ri" onClick={() => void sweep()}>
        Check GitHub now
      </button>
      {toast !== null && <div className="toast">{toast}</div>}
    </nav>
  );
}

function HealthBanner({ health }: { health: HealthOut | undefined }) {
  const [error, setError] = useState<string | null>(null);
  const stopped = stoppedSubscribers(health);
  const sweepFailing = sweepFailingBanner(health);
  const draining = drainingBanner(health);
  if (stopped.length === 0 && sweepFailing === null && draining === null) {
    return null;
  }

  async function skip(subscriber: StoppedSubscriber) {
    setError(null);
    try {
      await post(`/api/subscribers/${encodeURIComponent(subscriber.name)}/skip`, { fact_id: subscriber.factId });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    }
  }

  return (
    <div className="banner">
      {stopped.map((subscriber) => (
        <div key={subscriber.name}>
          {subscriber.name} stopped on Fact {subscriber.factId}: {subscriber.error}
          <button onClick={() => void skip(subscriber)}>Skip this Fact</button>
        </div>
      ))}
      {sweepFailing !== null && <div>{sweepFailing}</div>}
      {draining !== null && <div>{draining}</div>}
      {error !== null && <div>{error}</div>}
    </div>
  );
}

export function App() {
  const route = useRoute();
  const [raising, setRaising] = useState(false);
  const { data: notes, error } = useLiveQuery<NoteOut[]>("/api/notes?state=all");
  const openNotes = useMemo(() => notes?.filter((n) => n.state === "open"), [notes]);
  useNotifications(openNotes);

  const openCount = openNotes?.filter((n) => n.kind !== null).length ?? 0;
  const { data: health } = useLiveQuery<HealthOut>("/api/health");

  return (
    <div className="app">
      <HealthBanner health={health} />
      <Rail route={route} openCount={openCount} onRaise={() => setRaising(true)} />
      {route.page === "inbox" &&
        (notes === undefined ? <div className="page empty">{error ?? "Loading…"}</div> : <Inbox notes={notes} id={route.id} />)}
      {route.page === "projects" && <Projects id={route.id} />}
      {route.page === "tasks" && (route.id === undefined ? <Tasks /> : <Task id={route.id} />)}
      {raising && <RaiseNote onClose={() => setRaising(false)} />}
    </div>
  );
}
