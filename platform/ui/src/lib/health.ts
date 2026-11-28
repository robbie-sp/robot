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
 * The banner text for a GitHub sweep failing more than 30 minutes after the last
 * ok sweep (or with none ok yet), or null. It is failing since the last ok sweep.
 */
export function sweepFailingBanner(health: HealthOut | undefined): string | null {
  const sweep = health?.sweep;
  if (sweep === undefined || sweep.last_error_at === null) {
    return null;
  }
  const failedAt = Date.parse(sweep.last_error_at);
  if (sweep.last_ok_at !== null && failedAt - Date.parse(sweep.last_ok_at) <= SWEEP_FAILING_AFTER_MS) {
    return null;
  }
  const since = new Date(sweep.last_ok_at ?? sweep.last_error_at).toLocaleString();
  return `GitHub sweep failing since ${since}: ${sweep.last_error}`;
}
