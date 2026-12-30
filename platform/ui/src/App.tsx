import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, type HealthOut, type NoteOut, post, type SweepOut, useLiveQuery } from "./client";
import { HistoryNav } from "./components/HistoryNav";
import { RaiseNote } from "./components/RaiseNote";
import { drainingBanner, queuedBanner, type StoppedSubscriber, stoppedSubscribers, sweepFailingBanner } from "./lib/health";
import { describeView, type FeedbackContext, selectionText } from "./lib/feedback";
import { jump, load, type Nav, save, visit } from "./lib/history";
import { parseRoute, type Route } from "./lib/route";
import { sweepMessage } from "./lib/sweep";
import { useNotifications } from "./notify";
import { Inbox } from "./pages/Inbox";
import { Projects } from "./pages/Projects";
import { Task } from "./pages/Task";
import { Tasks } from "./pages/Tasks";

function useNav() {
  const [nav, setNav] = useState<Nav>(() => load(location.hash));
  const navRef = useRef(nav);
  const apply = useCallback((next: Nav) => {
    navRef.current = next;
    setNav(next);
    save(next);
  }, []);
  useEffect(() => {
    save(navRef.current);
    const onChange = () => apply(visit(navRef.current, location.hash));
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, [apply]);

  const go = useCallback(
    (index: number) => {
      const next = jump(navRef.current, index);
      apply(next);
      location.replace(next.entries[next.index] || "#/");
    },
    [apply],
  );
  const back = useCallback(() => go(navRef.current.index - 1), [go]);
  const forward = useCallback(() => go(navRef.current.index + 1), [go]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!e.altKey || (e.key !== "ArrowLeft" && e.key !== "ArrowRight")) return;
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      e.preventDefault();
      if (e.key === "ArrowLeft") back();
      else forward();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [back, forward]);

  return { nav, back, forward, go };
}

function Rail({
  route,
  openCount,
  onRaise,
  onFeedback,
  history,
}: {
  route: Route;
  openCount: number;
  onRaise: () => void;
  onFeedback: () => void;
  history: ReturnType<typeof useNav>;
}) {
  const [toast, setToast] = useState<string | null>(null);
  const item = (page: Route["page"], label: string, count?: number) => (
    <a className={`ri ${route.page === page ? "on" : ""}`} href={`#/${page}`}>
      {label}
      {count !== undefined && <span className="c">{count}</span>}
    </a>
  );

  async function sweep() {
    try {
      setToast(sweepMessage(await post<SweepOut>("/api/sources/github/sweep")));
    } catch (caught) {
      setToast(caught instanceof Error ? caught.message : String(caught));
    }
    window.setTimeout(() => setToast(null), 2200);
  }

  return (
    <nav className="rail">
      <div className="logo">robot</div>
      <HistoryNav nav={history.nav} onBack={history.back} onForward={history.forward} onGo={history.go} />
      {item("inbox", "Inbox", openCount)}
      {item("projects", "Projects")}
      {item("tasks", "Tasks")}
      <div className="rl">Actions</div>
      <button className="ri" onClick={onRaise}>
        + Raise note
      </button>
      <button className="ri" onMouseDown={(event) => event.preventDefault()} onClick={onFeedback}>
        Feedback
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
  const queued = queuedBanner(health);
  if (stopped.length === 0 && sweepFailing === null && draining === null && queued === null) {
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
      {queued !== null && <div>{queued}</div>}
      {error !== null && <div>{error}</div>}
    </div>
  );
}

export function App() {
  const history = useNav();
  const route = parseRoute(history.nav.entries[history.nav.index] ?? "");
  const [raising, setRaising] = useState(false);
  const [feedback, setFeedback] = useState<FeedbackContext | null>(null);
  const { data: notes, error } = useLiveQuery<NoteOut[]>("/api/notes?state=all");
  const openNotes = useMemo(() => notes?.filter((n) => n.state === "open"), [notes]);
  useNotifications(openNotes);

  const openCount = openNotes?.filter((n) => n.kind !== null).length ?? 0;
  const { data: health } = useLiveQuery<HealthOut>("/api/health");

  async function openFeedback() {
    const selection = selectionText(window.getSelection()?.toString() ?? "");
    const env = { at: new Date().toISOString(), viewport: `${innerWidth}×${innerHeight}`, selection };
    setFeedback(await describeView(route, location.hash, api, env));
  }

  return (
    <div className="app">
      <HealthBanner health={health} />
      <Rail route={route} openCount={openCount} onRaise={() => setRaising(true)} onFeedback={() => void openFeedback()} history={history} />
      {route.page === "inbox" &&
        (notes === undefined ? <div className="page empty">{error ?? "Loading…"}</div> : <Inbox notes={notes} id={route.id} />)}
      {route.page === "projects" && <Projects id={route.id} />}
      {route.page === "tasks" && (route.id === undefined ? <Tasks /> : <Task id={route.id} />)}
      {feedback !== null && <RaiseNote context={feedback} onClose={() => setFeedback(null)} />}
      {raising && <RaiseNote onClose={() => setRaising(false)} />}
    </div>
  );
}
