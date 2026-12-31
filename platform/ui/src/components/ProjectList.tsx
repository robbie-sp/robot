import { useLayoutEffect, useRef, useState } from "react";
import { type ProjectDetailOut, type ProjectOut, post, useLiveQuery } from "../client";
import { Pill } from "./Pill";

type Move = "top" | "up" | "down";

const MOVES: { move: Move; label: (title: string) => string; path: string }[] = [
  { move: "top", label: (title) => `Move ${title} to the top`, path: "M3 2.5h10M8 13.5V6M4.5 9 8 5.5 11.5 9" },
  { move: "up", label: (title) => `Move ${title} up`, path: "M4 10l4-4 4 4" },
  { move: "down", label: (title) => `Move ${title} down`, path: "M4 6l4 4 4-4" },
];

/** The rank a move asks for, from the Project's own. */
export function rankAfter(move: Move, rank: number): number {
  return { top: 1, up: rank - 1, down: rank + 1 }[move];
}

/** What a Project's pill says: its state, or that it is paused. */
export function statusOf(project: Pick<ProjectOut, "state" | "paused">): string {
  return project.paused ? "paused" : project.state;
}

function when(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: "short", timeStyle: "short" });
}

function ProjectCard({
  project,
  selected,
  last,
  moving,
  onMove,
}: {
  project: ProjectOut;
  selected: boolean;
  last: boolean;
  moving: boolean;
  onMove: (project: ProjectOut, move: Move, rank: number) => void;
}) {
  const { rank, title } = project;
  return (
    <div className={`card project ${selected ? "on" : ""}`} data-project={project.id}>
      {rank !== null && <span className="rank">{rank}</span>}
      <div className="body">
        <a className="t" href={`#/projects/${project.id}`}>
          {title}
        </a>
        <div className="s">
          <Pill value={statusOf(project)} />
          <span>{when(project.last_activity_at)}</span>
          {rank !== null && (
            <span className="moves">
              {MOVES.map(({ move, label, path }) => (
                <button
                  key={move}
                  data-move={move}
                  aria-label={label(title)}
                  title={label(title)}
                  disabled={moving || (move === "down" ? last : rank === 1)}
                  onClick={() => onMove(project, move, rankAfter(move, rank))}
                >
                  <svg viewBox="0 0 16 16" aria-hidden="true">
                    <path d={path} />
                  </svg>
                </button>
              ))}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}

/** The active Projects by rank, then the finished ones when asked for. */
export function ProjectListView({
  projects,
  selected,
  showFinished,
  moving,
  onMove,
}: {
  projects: ProjectOut[];
  selected: number | undefined;
  showFinished: boolean;
  moving: boolean;
  onMove: (project: ProjectOut, move: Move, rank: number) => void;
}) {
  const active = projects.filter((project) => project.rank !== null);
  const finished = projects.filter((project) => project.rank === null);
  const card = (project: ProjectOut) => (
    <ProjectCard
      key={project.id}
      project={project}
      selected={project.id === selected}
      last={project.rank === active.length}
      moving={moving}
      onMove={onMove}
    />
  );
  return (
    <>
      {active.length === 0 && <div className="empty">No active Projects</div>}
      {active.map(card)}
      {showFinished && finished.length > 0 && (
        <>
          <div className="lg">Done and abandoned</div>
          {finished.map(card)}
        </>
      )}
    </>
  );
}

/** The Projects, which the owner ranks here. */
export function ProjectList({ selected }: { selected: number | undefined }) {
  const { data: projects, error, reload } = useLiveQuery<ProjectOut[]>("/api/projects");
  const [showFinished, setShowFinished] = useState(false);
  const [moving, setMoving] = useState(false);
  const [moveError, setMoveError] = useState<string | null>(null);
  const list = useRef<HTMLDivElement>(null);
  const moved = useRef<{ id: number; move: Move } | null>(null);

  // A button loses focus when it is disabled or its card moves, so give it back once the move is over.
  useLayoutEffect(() => {
    if (moving || moved.current === null) {
      return;
    }
    const { id, move } = moved.current;
    moved.current = null;
    const card = list.current?.querySelector(`[data-project="${id}"]`);
    const button =
      card?.querySelector<HTMLButtonElement>(`[data-move="${move}"]:enabled`) ??
      card?.querySelector<HTMLButtonElement>("button:enabled");
    button?.focus();
  }, [moving]);

  async function onMove(project: ProjectOut, move: Move, rank: number) {
    moved.current = { id: project.id, move };
    setMoving(true);
    setMoveError(null);
    try {
      await post<ProjectDetailOut>(`/api/projects/${project.id}/rank`, { rank });
      await reload();
    } catch (caught) {
      setMoveError(caught instanceof Error ? caught.message : String(caught));
    }
    setMoving(false);
  }

  return (
    <div className="list">
      <div className="lh">
        <h2>Projects</h2>
        <span className="sp" />
        <button
          className={`chip ${showFinished ? "on" : ""}`}
          aria-pressed={showFinished}
          onClick={() => setShowFinished(!showFinished)}
        >
          Show done and abandoned
        </button>
      </div>
      {moveError !== null && (
        <div className="err" role="alert">
          {moveError}
        </div>
      )}
      <div className="ls" ref={list}>
        {projects === undefined ? (
          <div className="empty">{error ?? "Loading…"}</div>
        ) : (
          <ProjectListView
            projects={projects}
            selected={selected}
            showFinished={showFinished}
            moving={moving}
            onMove={(project, move, rank) => void onMove(project, move, rank)}
          />
        )}
      </div>
    </div>
  );
}
