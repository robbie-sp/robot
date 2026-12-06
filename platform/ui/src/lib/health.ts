import type { HealthOut } from "../client";

const SWEEP_FAILING_AFTER_MS = 30 * 60 * 1000;

export interface StoppedSubscriber {
  name: string;
  error: string;
  factId: number;
}

/** Each subscriber that stopped, with its error and the Fact it stopped on. */
export function stoppedSubscribers(health: HealthOut | undefined): StoppedSubscriber[] {
  return Object.entries(health?.stopped ?? {}).map(([name, stopped]) => ({
    name,
    error: stopped.error,
    factId: stopped.fact_id,
  }));
}

/**
 * The banner text for a GitHub sweep failing for more than 30 minutes at `now`,
 * or null. It is failing since the first failed sweep after the last ok one.
 */
export function sweepFailingBanner(health: HealthOut | undefined, now: number = Date.now()): string | null {
  const sweep = health?.sweep;
  if (sweep === undefined || sweep.failing_since === null) {
    return null;
  }
  if (now - Date.parse(sweep.failing_since) <= SWEEP_FAILING_AFTER_MS) {
    return null;
  }
  const since = new Date(sweep.failing_since).toLocaleString();
  return `GitHub sweep failing since ${since}: ${sweep.last_error}`;
}

/** The banner text while a restart waits for running Sessions to finish, or null. */
export function drainingBanner(health: HealthOut | undefined): string | null {
  return health?.draining === true ? "Restart waiting for running Sessions to finish" : null;
}

/** The banner text while Steps wait behind the Session limit, or null. */
export function queuedBanner(health: HealthOut | undefined): string | null {
  if (health === undefined || health.queued.length === 0) {
    return null;
  }
  return `${health.queued.length} queued, ${health.sessions.length} of ${health.max_sessions} Sessions running`;
}
