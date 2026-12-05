import { useState } from "react";
import { Details } from "../components/Details";
import { Pill } from "../components/Pill";
import { CreateTask } from "../components/CreateTask";
import { type TaskOut, useLiveQuery } from "../client";

const FINISHED = ["done", "abandoned"];

/** The Tasks to list: finished ones only when asked for, and only Project-less ones when narrowed. */
export function visibleTasks(tasks: TaskOut[], showFinished: boolean, noProjectOnly: boolean): TaskOut[] {
  return tasks.filter(
    (t) => (showFinished || !FINISHED.includes(t.state)) && (!noProjectOnly || t.project_id === null),
  );
}

/** What the Project column says: a link target's label, or "No Project". */
export function projectLabel(task: Pick<TaskOut, "project_id">): string {
  return task.project_id === null ? "No Project" : `Project ${task.project_id}`;
}

export function Tasks() {
  const { data: tasks, error } = useLiveQuery<TaskOut[]>("/api/tasks");
  const [showFinished, setShowFinished] = useState(false);
  const [noProjectOnly, setNoProjectOnly] = useState(false);
  const [creating, setCreating] = useState(false);
  const shown = tasks && visibleTasks(tasks, showFinished, noProjectOnly);

  return (
    <div className="page">
      <div className="row">
        <h1>Tasks</h1>
        <span className="sp" />
        <button className={`chip ${noProjectOnly ? "on" : ""}`} onClick={() => setNoProjectOnly(!noProjectOnly)}>
          No Project
        </button>
        <button className={`chip ${showFinished ? "on" : ""}`} onClick={() => setShowFinished(!showFinished)}>
          Show done and abandoned
        </button>
        <button className="btn p" onClick={() => setCreating(true)}>
          New Task
        </button>
      </div>
      {shown === undefined && <div className="empty">{error ?? "Loading…"}</div>}
      {shown?.length === 0 && <div className="empty">No Tasks</div>}
      {shown !== undefined && shown.length > 0 && (
        <table className="t">
          <thead>
            <tr>
              <th>Task</th>
              <th>Project</th>
              <th>State</th>
              <th>Step</th>
              <th>Details</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((task) => (
              <tr key={task.id} className="cl" onClick={() => (location.hash = `#/tasks/${task.id}`)}>
                <td>{task.title}</td>
                <td>
                  {task.project_id === null ? (
                    <span className="sub">{projectLabel(task)}</span>
                  ) : (
                    <a href={`#/projects/${task.project_id}`} onClick={(event) => event.stopPropagation()}>
                      {projectLabel(task)}
                    </a>
                  )}
                </td>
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
      )}
      {creating && <CreateTask onClose={() => setCreating(false)} />}
    </div>
  );
}
