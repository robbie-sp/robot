import { useState } from "react";
import { Details } from "../components/Details";
import { Documents } from "../components/Documents";
import { Markdown } from "../components/Markdown";
import { Pill } from "../components/Pill";
import { SessionLog } from "../components/SessionLog";
import { StepResult } from "../components/StepResult";
import { type SessionOut, type StepOut, type TaskDetailOut, post, useLiveQuery, useRepository } from "../client";

const FINISHED = ["done", "abandoned"];

function Session({ session }: { session: SessionOut }) {
  const [showLog, setShowLog] = useState(false);
  return (
    <div className="box sunk">
      <div className="row">
        <span className="mono">Session {session.id}</span>
        <Pill value={session.state} />
        <span className="sub">
          {session.mode}
          {session.cost_usd !== null && ` · $${session.cost_usd.toFixed(2)}`}
          {session.tokens !== null && ` · ${session.tokens} tokens`}
        </span>
        <span className="sp" />
        <button className="btn sm ghost" onClick={() => setShowLog(!showLog)}>
          {showLog ? "Hide log" : "Log"}
        </button>
      </div>
      {session.error !== null && <div className="err">{session.error}</div>}
      {showLog && <SessionLog sessionId={session.id} />}
    </div>
  );
}

export function Step({ step }: { step: StepOut }) {
  return (
    <div className="box">
      <div className="row">
        <Pill value={step.kind} />
        <Pill value={step.state} />
      </div>
      {step.sessions.map((session) => (
        <Session key={session.id} session={session} />
      ))}
      {step.result !== null && <StepResult result={step.result} />}
    </div>
  );
}

export function Task({ id }: { id: number }) {
  const { data: task, error } = useLiveQuery<TaskDetailOut>(`/api/tasks/${id}`);
  const repository = useRepository();
  const [abandonError, setAbandonError] = useState<string | null>(null);

  if (task === undefined) {
    return <div className="page empty">{error ?? "Loading…"}</div>;
  }

  async function abandon() {
    if (!confirm("Abandon this Task?")) {
      return;
    }
    try {
      await post(`/api/tasks/${id}/abandon`, {});
    } catch (caught) {
      setAbandonError(caught instanceof Error ? caught.message : String(caught));
    }
  }

  return (
    <div className="page">
      <div className="meta">
        <Pill value={task.state} />
        {task.project_id !== null && (
          <a className="ext" href={`#/projects/${task.project_id}`}>
            Project {task.project_id}
          </a>
        )}
        <Details details={task.details} />
      </div>
      <h1>{task.title}</h1>
      {task.blocked_reason !== null && (
        <div className="err">
          Blocked on {task.blocked_on}: {task.blocked_reason}
        </div>
      )}
      {task.description.trim() !== "" && (
        <div className="prose">
          <Markdown breaks repository={repository}>
            {task.description}
          </Markdown>
        </div>
      )}

      {task.project_id !== null && <Documents projectId={task.project_id} taskId={task.id} />}

      <h3>Steps</h3>
      {task.steps.map((step) => (
        <Step key={step.id} step={step} />
      ))}

      <h3>Requests and decisions</h3>
      <table className="t">
        <tbody>
          {task.requests.map((request) => (
            <tr key={request.id}>
              <td className="mono">{request.type}</td>
              <td>{request.principal}</td>
              <td>{request.gate}</td>
              <td>
                <Pill value={request.state} />
              </td>
              <td>{request.note_id !== null && <a className="ext" href={`#/inbox/${request.note_id}`}>Note {request.note_id}</a>}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>Items</h3>
      {task.items.length === 0 && <div className="sub">None</div>}
      {task.items.map((item) => (
        <div key={item.id} className="box">
          <div className="row">
            <span className="tag">{item.kind}</span>
            <Pill value={item.trust_level} />
            <span>{item.originator}</span>
            <span className="sub">{item.handled ? "handled" : "unhandled"}</span>
            <span className="sp" />
            <a className="ext" href={item.url} target="_blank" rel="noreferrer">
              Open
            </a>
          </div>
          <div className="quote">{item.body}</div>
        </div>
      ))}

      <h3>Notes</h3>
      {task.notes.length === 0 && <div className="sub">None</div>}
      {task.notes.map((note) => (
        <a key={note.id} className="card" href={`#/inbox/${note.id}`}>
          <div className="t">
            {note.kind !== null && <Pill value={note.kind} />}
            <span>{note.title}</span>
            <Pill value={note.state} />
          </div>
        </a>
      ))}

      <h3>History</h3>
      <details>
        <summary>{task.facts.length} Facts</summary>
        <table className="t">
          <tbody>
            {task.facts.map((fact) => (
              <tr key={fact.id}>
                <td className="sub">{new Date(fact.at).toLocaleString()}</td>
                <td className="mono">{fact.type}</td>
                <td>{fact.principal}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>

      {!FINISHED.includes(task.state) && (
        <div className="acts">
          <button className="btn danger" onClick={() => void abandon()}>
            Abandon
          </button>
        </div>
      )}
      {abandonError !== null && <div className="err">{abandonError}</div>}
    </div>
  );
}
