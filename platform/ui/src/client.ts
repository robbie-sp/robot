import { useCallback, useEffect, useRef, useState } from "react";
import type { components } from "./api";

type Schemas = components["schemas"];
export type Detail = Schemas["Detail"];
export type NoteOut = Schemas["NoteOut"];
export type ProjectOut = Schemas["ProjectOut"];
export type ProjectDetailOut = Schemas["ProjectDetailOut"];
export type TaskOut = Schemas["TaskOut"];
export type TaskDetailOut = Schemas["TaskDetailOut"];
export type StepOut = Schemas["StepOut"];
export type SessionOut = Schemas["SessionOut"];
export type SessionLogEntry = Schemas["SessionLogEntry"];
export type AppOut = Schemas["AppOut"];
export type NoteField = Schemas["NoteField"];
export type HealthOut = Schemas["HealthOut"];
export type SweepOut = Schemas["SweepOut"];
export type DocumentOut = Schemas["DocumentOut"];

const RECONNECT_MS = 2000;

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
  }
}

async function request(path: string, init?: RequestInit): Promise<Response> {
  const headers: Record<string, string> =
    init?.body === undefined ? {} : { "Content-Type": "application/json" };
  const response = await fetch(path, { ...init, headers: { ...headers, ...init?.headers } });
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail =
      typeof body === "object" && body !== null && "detail" in body && typeof body.detail === "string"
        ? body.detail
        : response.statusText;
    throw new ApiError(response.status, detail);
  }
  return response;
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const text = await (await request(path, init)).text();
  return (text === "" ? undefined : JSON.parse(text)) as T;
}

/** GET `path` as plain text, for the endpoints that serve markdown. */
export async function getText(path: string): Promise<string> {
  return (await request(path)).text();
}

export function post<T>(path: string, body?: unknown): Promise<T> {
  return api<T>(path, {
    method: "POST",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

/** One WebSocket shared by every live query; it reconnects 2s after a close. */
const listeners = new Set<() => void>();
const connection: { socket: WebSocket | null; retry: number | null } = { socket: null, retry: null };

function connect(): void {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  const socket = new WebSocket(`${scheme}://${location.host}/api/ws`);
  connection.socket = socket;
  socket.onmessage = () => listeners.forEach((refetch) => refetch());
  socket.onclose = () => {
    connection.socket = null;
    if (listeners.size > 0) {
      connection.retry = window.setTimeout(connect, RECONNECT_MS);
    }
  };
}

function subscribe(refetch: () => void): () => void {
  listeners.add(refetch);
  if (connection.socket === null && connection.retry === null) {
    connect();
  }
  return () => {
    listeners.delete(refetch);
    if (listeners.size === 0) {
      if (connection.retry !== null) {
        window.clearTimeout(connection.retry);
        connection.retry = null;
      }
      connection.socket?.close();
    }
  };
}

export interface LiveQuery<T> {
  data: T | undefined;
  error: string | undefined;
  /** Refetch now; resolves once `data` is at least that recent, or the request failed. */
  reload: () => Promise<void>;
}

/** GET `path` and refetch on every WebSocket message, including Hello. */
export function useLiveQuery<T>(path: string): LiveQuery<T> {
  const [state, setState] = useState<Omit<LiveQuery<T>, "reload">>({ data: undefined, error: undefined });
  const latest = useRef(0);
  /** The newest request whose response is shown; older responses arriving later are dropped. */
  const shown = useRef(0);

  const reload = useCallback(async () => {
    const request = ++latest.current;
    const show = (update: (previous: Omit<LiveQuery<T>, "reload">) => Omit<LiveQuery<T>, "reload">) => {
      if (request > shown.current) {
        shown.current = request;
        setState(update);
      }
    };
    await api<T>(path).then(
      (data) => show(() => ({ data, error: undefined })),
      (error: unknown) => show((previous) => ({ ...previous, error: String(error) })),
    );
  }, [path]);

  useEffect(() => {
    setState({ data: undefined, error: undefined });
    void reload();
    const unsubscribe = subscribe(() => void reload());
    return () => {
      // Responses to requests for the old path are not for the new one.
      shown.current = latest.current;
      unsubscribe();
    };
  }, [reload]);

  return { ...state, reload };
}

/** The repository that holds Core, and the ref its files are read at; `undefined` when unknown. */
export type Repository = Schemas["RepositoryOut"];

let repository: Promise<Repository | undefined> | undefined;

/** Load the repository once; a failure is `undefined` and is not remembered, so the next call retries. */
export function loadRepository(fetcher: () => Promise<Repository>): Promise<Repository | undefined> {
  repository ??= fetcher().then(
    (value) => value,
    () => {
      repository = undefined;
      return undefined;
    },
  );
  return repository;
}

/** Forget the loaded repository, for tests. */
export function resetRepository(): void {
  repository = undefined;
}

/** The repository, `undefined` while loading or when the request failed. */
export function useRepository(): Repository | undefined {
  const [value, setValue] = useState<Repository | undefined>(undefined);
  useEffect(() => {
    let current = true;
    void loadRepository(() => api<Repository>("/api/repository")).then((loaded) => current && setValue(loaded));
    return () => {
      current = false;
    };
  }, []);
  return value;
}
