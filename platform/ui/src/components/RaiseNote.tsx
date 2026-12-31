import { useState } from "react";
import { type FeedbackContext, formatContext } from "../lib/feedback";
import { type AppOut, type NoteField, type NoteOut, type ProjectOut, post, useLiveQuery } from "../client";

const NEW_PROJECT = "new";

/** The Note text for feedback: the owner's words, then the context block. */
export function feedbackText(text: string, context: FeedbackContext): string {
  return `${text}\n\n${formatContext(context)}`;
}

/** The target a feedback dialog starts on: the Project in view if a Note can be about it, else a new Project. */
export function defaultTarget(context: FeedbackContext, noteable: ProjectOut[]): string {
  const id = context.project?.id;
  return id !== undefined && noteable.some((p) => p.id === id) ? String(id) : NEW_PROJECT;
}

/** The value of each note field: what the owner chose, else its first choice, else empty. */
export function subjectOf(fields: NoteField[], chosen: Record<string, string>): Record<string, string> {
  return Object.fromEntries(fields.map((field) => [field.name, chosen[field.name] ?? field.choices?.[0] ?? ""]));
}

/** The front-door app's note fields: a field with choices as a select, any other as a text input. */
/** The Projects a Note can be about: active and done ones. */
export function noteableProjects(projects: ProjectOut[]): ProjectOut[] {
  return projects.filter((p) => p.state === "active" || p.state === "done");
}

export function NoteFields({
  fields,
  values,
  onChange,
}: {
  fields: NoteField[];
  values: Record<string, string>;
  onChange: (name: string, value: string) => void;
}) {
  return (
    <>
      {fields.map((field) =>
        field.choices ? (
          <select
            key={field.name}
            className="input"
            title={field.label}
            value={values[field.name]}
            onChange={(event) => onChange(field.name, event.target.value)}
          >
            {field.choices.map((choice) => (
              <option key={choice}>{choice}</option>
            ))}
          </select>
        ) : (
          <input
            key={field.name}
            className="input"
            placeholder={field.label}
            value={values[field.name]}
            onChange={(event) => onChange(field.name, event.target.value)}
          />
        ),
      )}
    </>
  );
}

/** Raise a Note about an active or done Project, or to the front-door app with its note fields. */
export function RaiseNote({
  projectId,
  context,
  onClose,
}: {
  projectId?: number;
  context?: FeedbackContext;
  onClose: () => void;
}) {
  const apps = useLiveQuery<AppOut[]>("/api/apps");
  const projects = useLiveQuery<ProjectOut[]>("/api/projects");
  const [picked, setTarget] = useState<string | null>(projectId === undefined ? null : String(projectId));
  const [chosen, setChosen] = useState<Record<string, string>>({});
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const fields = apps.data?.find((app) => app.front_door)?.note_fields ?? [];
  const subject = subjectOf(fields, chosen);
  const noteable = noteableProjects(projects.data ?? []);
  const target = picked ?? (context ? defaultTarget(context, noteable) : NEW_PROJECT);
  const sent = context ? feedbackText(text, context) : text;

  async function submit() {
    setBusy(true);
    setError(null);
    const body = target === NEW_PROJECT ? { text: sent, subject } : { text: sent, project_id: Number(target) };
    try {
      const note = await post<NoteOut>("/api/notes", body);
      onClose();
      location.hash = `#/inbox/${note.id}`;
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
      setBusy(false);
    }
  }

  return (
    <div className="ov" onClick={(event) => event.target === event.currentTarget && onClose()}>
      <div className="modal">
        <div className="mh">{context ? "Send feedback" : "Raise a note"}</div>
        <div className="mb">
          <textarea
            className="input"
            rows={6}
            autoFocus
            placeholder={context ? "What should change?" : "What do you want done?"}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <div className="row wrap" style={{ marginTop: 12 }}>
            <select
              className="input"
              value={target}
              disabled={projectId !== undefined}
              onChange={(event) => setTarget(event.target.value)}
            >
              <option value={NEW_PROJECT}>New Project</option>
              {noteable.map((p) => (
                <option key={p.id} value={p.id}>
                  About: {p.title}
                </option>
              ))}
            </select>
            {target === NEW_PROJECT && (
              <NoteFields
                fields={fields}
                values={subject}
                onChange={(name, value) => setChosen({ ...chosen, [name]: value })}
              />
            )}
            <div className="row end">
              <button className="btn ghost" onClick={onClose}>
                Cancel
              </button>
              <button className="btn p" disabled={busy || text.trim() === ""} onClick={() => void submit()}>
                {context ? "Send" : "Raise"}
              </button>
            </div>
          </div>
          {context && (
            <>
              <div className="rl" style={{ marginTop: 12 }}>
                Context sent with it
              </div>
              <pre className="input" style={{ whiteSpace: "pre-wrap", margin: 0 }}>
                {formatContext(context)}
              </pre>
            </>
          )}
          {error !== null && <div className="err">{error}</div>}
        </div>
      </div>
    </div>
  );
}
