import { useState } from "react";
import { Pill } from "../components/Pill";
import { RaiseNote } from "../components/RaiseNote";
import { type ProjectDetailOut, type ProjectOut, post, useLiveQuery } from "../client";

function when(iso: string): string {
  return new Date(iso).toLocaleString();
}

function ProjectDetail({ id }: { id: number }) {
  const { data: project, error } = useLiveQuery<ProjectDetailOut>(`/api/projects/${id}`);
  const [raising, setRaising] = useState(false);
  const [abandonError, setAbandonError] = useState<string | null>(null);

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
      setAbandonError(caught instanceof Error ? caught.message : String(caught));
    }
  }

  return (
    <div className="det">
      <div className="meta">
        <Pill value={project.state} />
        <span className="tag">{project.repo}</span>
        <span>last activity {when(project.last_activity_at)}</span>
      </div>
      <h1>{project.title}</h1>
      <div className="prose">{project.goal}</div>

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
                {task.pr_url !== null && (
                  <a className="ext" href={task.pr_url} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()}>
                    PR #{task.pr_number}
                  </a>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>Project plan</h3>
      <details>
        <summary>{project.plan_steps.length} Steps</summary>
        {project.plan_steps.map((step) => (
          <div key={step.id} className="box">
            <div className="row">
              <Pill value={step.kind} />
              <Pill value={step.state} />
            </div>
            {step.result !== null && <pre className="json">{JSON.stringify(step.result, null, 2)}</pre>}
          </div>
        ))}
      </details>

      {project.state === "active" && (
        <div className="acts">
          <button className="btn" onClick={() => setRaising(true)}>
            Raise a note about this Project
          </button>
          <button className="btn danger" onClick={() => void abandon()}>
            Abandon
          </button>
        </div>
      )}
      {abandonError !== null && <div className="err">{abandonError}</div>}
      {raising && <RaiseNote projectId={id} onClose={() => setRaising(false)} />}
    </div>
  );
}

export function Projects({ id }: { id: number | undefined }) {
  const { data: projects, error } = useLiveQuery<ProjectOut[]>("/api/projects");
  return (
    <div className="view">
      <div className="list">
        <div className="lh">
          <h2>Projects</h2>
        </div>
        <div className="ls">
          {projects === undefined && <div className="empty">{error ?? "Loading…"}</div>}
          {projects?.length === 0 && <div className="empty">No Projects yet</div>}
          {projects?.map((project) => (
            <a key={project.id} className={`card ${project.id === id ? "on" : ""}`} href={`#/projects/${project.id}`}>
              <div className="t">{project.title}</div>
              <div className="s">
                <Pill value={project.state} />
                <span>{when(project.last_activity_at)}</span>
              </div>
            </a>
          ))}
        </div>
      </div>
      {id === undefined ? <div className="det empty">Select a Project</div> : <ProjectDetail key={id} id={id} />}
    </div>
  );
}
