import { useState } from "react";
import { Details } from "../components/Details";
import { Documents } from "../components/Documents";
import { Markdown } from "../components/Markdown";
import { Pill } from "../components/Pill";
import { ProjectList, statusOf } from "../components/ProjectList";
import { RaiseNote } from "../components/RaiseNote";
import { StepResult } from "../components/StepResult";
import { type ProjectDetailOut, post, useLiveQuery, useRepository } from "../client";

function when(iso: string): string {
  return new Date(iso).toLocaleString();
}

/** The fields of a revision that differ from the Project; empty when nothing changed. */
/** What the owner may do on a Project: edit and raise a Note while active or done; the rest only while active. */
export function actionsOf(state: string): { edit: boolean; pause: boolean; abandon: boolean } {
  const active = state === "active";
  return { edit: active || state === "done", pause: active, abandon: active };
}

export function revisionOf(
  project: { title: string; goal: string },
  title: string,
  goal: string,
): { title?: string; goal?: string } {
  const revision: { title?: string; goal?: string } = {};
  if (title.trim() !== project.title) {
    revision.title = title;
  }
  if (goal.trim() !== project.goal) {
    revision.goal = goal;
  }
  return revision;
}

/** The title and goal as inputs, with Save and Cancel. */
export function ProjectEditForm({
  title,
  goal,
  onTitle,
  onGoal,
  onSave,
  onCancel,
}: {
  title: string;
  goal: string;
  onTitle: (value: string) => void;
  onGoal: (value: string) => void;
  onSave: () => void;
  onCancel: () => void;
}) {
  return (
    <div className="edit">
      <input className="input" aria-label="Title" value={title} onChange={(event) => onTitle(event.target.value)} />
      <textarea
        className="input"
        aria-label="Goal"
        rows={6}
        value={goal}
        onChange={(event) => onGoal(event.target.value)}
      />
      <div className="acts">
        <button className="btn p" onClick={onSave}>
          Save
        </button>
        <button className="btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </div>
  );
}

function ProjectDetail({ id }: { id: number }) {
  const { data: project, error } = useLiveQuery<ProjectDetailOut>(`/api/projects/${id}`);
  const repository = useRepository();
  const [raising, setRaising] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [draft, setDraft] = useState<{ title: string; goal: string } | null>(null);

  if (project === undefined) {
    return <div className="det empty">{error ?? "Loading…"}</div>;
  }

  async function abandon() {
    if (!confirm("Abandon this Project?")) {
      return;
    }
    try {
      await post(`/api/projects/${id}/abandon`, {});
    } catch (caught) {
      setActionError(caught instanceof Error ? caught.message : String(caught));
    }
  }

  async function setPaused(paused: boolean) {
    try {
      await post(`/api/projects/${id}/${paused ? "pause" : "unpause"}`);
      setActionError(null);
    } catch (caught) {
      setActionError(caught instanceof Error ? caught.message : String(caught));
    }
  }

  async function save() {
    if (draft === null || project === undefined) {
      return;
    }
    const revision = revisionOf(project, draft.title, draft.goal);
    try {
      if (Object.keys(revision).length > 0) {
        await post(`/api/projects/${id}/revise`, revision);
      }
      setDraft(null);
      setActionError(null);
    } catch (caught) {
      setActionError(caught instanceof Error ? caught.message : String(caught));
    }
  }

  return (
    <div className="det">
      <div className="meta">
        <Pill value={statusOf(project)} />
        {project.rank !== null && <span>Rank {project.rank}</span>}
        <Details details={project.details} />
        <span>last activity {when(project.last_activity_at)}</span>
      </div>
      {project.paused && <div className="notice">No Step or Task starts until you unpause this Project.</div>}
      {draft === null ? (
        <>
          <h1>{project.title}</h1>
          {project.goal.trim() !== "" && (
            <div className="prose">
              <Markdown breaks repository={repository}>
                {project.goal}
              </Markdown>
            </div>
          )}
        </>
      ) : (
        <ProjectEditForm
          title={draft.title}
          goal={draft.goal}
          onTitle={(title) => setDraft({ ...draft, title })}
          onGoal={(goal) => setDraft({ ...draft, goal })}
          onSave={() => void save()}
          onCancel={() => {
            setDraft(null);
            setActionError(null);
          }}
        />
      )}

      <h3>Tasks</h3>
      <table className="t">
        <tbody>
          {project.tasks.map((task) => (
            <tr key={task.id} className="cl" onClick={() => (location.hash = `#/tasks/${task.id}`)}>
              <td>{task.title}</td>
              <td>
                <Pill value={task.state} />
              </td>
              <td>
                {task.current_step_kind !== null && task.current_step_state !== null && (
                  <span className="sub">
                    {task.current_step_kind} · {task.current_step_state}
                  </span>
                )}
              </td>
              <td>
                <Details details={task.details} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <Documents projectId={id} />

      <h3>Project plan</h3>
      <details>
        <summary>{project.plan_steps.length} Steps</summary>
        {project.plan_steps.map((step) => (
          <div key={step.id} className="box">
            <div className="row">
              <Pill value={step.kind} />
              <Pill value={step.state} />
            </div>
            {step.result !== null && <StepResult result={step.result} />}
          </div>
        ))}
      </details>

      {actionsOf(project.state).edit && (
        <div className="acts">
          {draft === null && (
            <button className="btn" onClick={() => setDraft({ title: project.title, goal: project.goal })}>
              Edit title and goal
            </button>
          )}
          <button className="btn" onClick={() => setRaising(true)}>
            Raise a note about this Project
          </button>
          {actionsOf(project.state).pause && (
            <button className="btn" onClick={() => void setPaused(!project.paused)}>
              {project.paused ? "Unpause" : "Pause"}
            </button>
          )}
          {actionsOf(project.state).abandon && (
            <button className="btn danger" onClick={() => void abandon()}>
              Abandon
            </button>
          )}
        </div>
      )}
      {actionError !== null && <div className="err">{actionError}</div>}
      {raising && <RaiseNote projectId={id} onClose={() => setRaising(false)} />}
    </div>
  );
}

export function Projects({ id }: { id: number | undefined }) {
  return (
    <div className="view">
      <ProjectList selected={id} />
      {id === undefined ? <div className="det empty">Select a Project</div> : <ProjectDetail key={id} id={id} />}
    </div>
  );
}
