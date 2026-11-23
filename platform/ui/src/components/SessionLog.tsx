import { type SessionLogEntry, useLiveQuery } from "../client";

function Entry({ entry }: { entry: SessionLogEntry }) {
  switch (entry.kind) {
    case "tool_call":
      return (
        <div>
          <span className="tc">▸ {entry.tool}</span> <span className="dim">{entry.text}</span>
        </div>
      );
    case "tool_result":
      return <div className="dim">{entry.text}</div>;
    case "error":
      return <div className="bad">{entry.text}</div>;
    case "text":
      return <div>{entry.text}</div>;
  }
}

export function SessionLog({ sessionId }: { sessionId: number }) {
  const { data, error } = useLiveQuery<SessionLogEntry[]>(`/api/sessions/${sessionId}/log`);
  if (error !== undefined) {
    return <div className="sub">No log for this Session ({error})</div>;
  }
  if (data === undefined) {
    return <div className="sub">Loading log…</div>;
  }
  return (
    <div className="term">
      {data.map((entry, index) => (
        <Entry key={index} entry={entry} />
      ))}
    </div>
  );
}
