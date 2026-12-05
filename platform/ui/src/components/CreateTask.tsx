import { useState } from "react";
import { type AppOut, type TaskDetailOut, post, useLiveQuery } from "../client";

export type TaskSeed = { app?: string; title?: string; description?: string };

/** The apps a Task can be made for: those that declare at least one task type. */
export function offeredApps(apps: AppOut[]): AppOut[] {
  return apps.filter((app) => app.task_types.length > 0);
}

/** The app and task type to start from: the seed's app if offered, else the first offered app. */
export function defaultChoice(apps: AppOut[], seedApp?: string): { app: string; taskType: string } {
  const offered = offeredApps(apps);
  const app = offered.find((a) => a.name === seedApp) ?? offered[0];
  return { app: app?.name ?? "", taskType: app?.task_types[0] ?? "" };
}

/** The body of `POST /api/tasks`. */
export function taskBody(app: string, taskType: string, title: string, description: string) {
  return { app, task_type: taskType, title: title.trim(), description };
}

export function CreateTaskForm({
  apps,
  app,
  taskType,
  title,
  description,
  error,
  busy,
  onApp,
  onTaskType,
  onTitle,
  onDescription,
  onCreate,
  onClose,
}: {
  apps: AppOut[];
  app: string;
  taskType: string;
  title: string;
  description: string;
  error: string | null;
  busy: boolean;
  onApp: (app: string) => void;
  onTaskType: (taskType: string) => void;
  onTitle: (title: string) => void;
  onDescription: (description: string) => void;
  onCreate: () => void;
  onClose: () => void;
}) {
  const offered = offeredApps(apps);
  const types = offered.find((a) => a.name === app)?.task_types ?? [];
  return (
    <div className="ov" onClick={(event) => event.target === event.currentTarget && onClose()}>
      <div className="modal">
        <div className="mh">New Task</div>
        <div className="mb">
          <input
            className="input"
            autoFocus
            placeholder="Title"
            value={title}
            onChange={(event) => onTitle(event.target.value)}
          />
          <textarea
            className="input"
            rows={6}
            style={{ marginTop: 12 }}
            placeholder="Description"
            value={description}
            onChange={(event) => onDescription(event.target.value)}
          />
          <div className="row wrap" style={{ marginTop: 12 }}>
            <select className="input" title="App" value={app} onChange={(event) => onApp(event.target.value)}>
              {offered.map((a) => (
                <option key={a.name}>{a.name}</option>
              ))}
            </select>
            <select
              className="input"
              title="Task type"
              value={taskType}
              onChange={(event) => onTaskType(event.target.value)}
            >
              {types.map((type) => (
                <option key={type}>{type}</option>
              ))}
            </select>
            <div className="row end">
              <button className="btn ghost" onClick={onClose}>
                Cancel
              </button>
              <button className="btn p" disabled={busy || title.trim() === "" || app === ""} onClick={onCreate}>
                Create
              </button>
            </div>
          </div>
          {error !== null && <div className="err">{error}</div>}
        </div>
      </div>
    </div>
  );
}

/** Make a Task with no Project, optionally filled from a Note; lands on the new Task. */
export function CreateTask({ initial, onClose }: { initial?: TaskSeed; onClose: () => void }) {
  const apps = useLiveQuery<AppOut[]>("/api/apps").data ?? [];
  const [chosenApp, setApp] = useState<string | null>(null);
  const [chosenType, setType] = useState<string | null>(null);
  const [title, setTitle] = useState(initial?.title ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const fallback = defaultChoice(apps, initial?.app);
  const app = chosenApp ?? fallback.app;
  const types = offeredApps(apps).find((a) => a.name === app)?.task_types ?? [];
  const taskType = chosenType !== null && types.includes(chosenType) ? chosenType : (types[0] ?? "");

  async function create() {
    setBusy(true);
    setError(null);
    try {
      const task = await post<TaskDetailOut>("/api/tasks", taskBody(app, taskType, title, description));
      onClose();
      location.hash = `#/tasks/${task.id}`;
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
      setBusy(false);
    }
  }

  return (
    <CreateTaskForm
      apps={apps}
      app={app}
      taskType={taskType}
      title={title}
      description={description}
      error={error}
      busy={busy}
      onApp={(next) => {
        setApp(next);
        setType(null);
      }}
      onTaskType={setType}
      onTitle={setTitle}
      onDescription={setDescription}
      onCreate={() => void create()}
      onClose={onClose}
    />
  );
}
