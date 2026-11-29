import { useState } from "react";
import { Details } from "../components/Details";
import { Pill } from "../components/Pill";
import { type TaskOut, useLiveQuery } from "../client";

const FINISHED = ["done", "abandoned"];

export function Tasks() {
  const { data: tasks, error } = useLiveQuery<TaskOut[]>("/api/tasks");
  const [showFinished, setShowFinished] = useState(false);
  const shown = tasks?.filter((t) => showFinished || !FINISHED.includes(t.state));

  return (
    <div className="page">
      <div className="row">
        <h1>Tasks</h1>
        <span className="sp" />
        <button className={`chip ${showFinished ? "on" : ""}`} onClick={() => setShowFinished(!showFinished)}>
          Show done and abandoned
        </button>
      </div>
      {shown === undefined && <div className="empty">{error ?? "Loading…"}</div>}
      {shown?.length === 0 && <div className="empty">No Tasks</div>}
      {shown !== undefined && shown.length > 0 && (
        <table className="t">
          <thead>
            <tr>
              <th>Task</th>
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
    </div>
  );
}
