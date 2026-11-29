import { expect, test } from "vitest";
import type { HealthOut } from "../client";
import { drainingBanner, stoppedSubscribers, sweepFailingBanner } from "./health";

function health(overrides: Partial<HealthOut> = {}): HealthOut {
  return {
    stopped: {},
    sweep: { last_ok_at: null, last_error: null, last_error_at: null, failing_since: null },
    sessions: [],
    draining: false,
    ...overrides,
  };
}

const NOW = Date.parse("2026-11-28T10:00:00Z");

test("stoppedSubscribers is empty while every subscriber runs", () => {
  expect(stoppedSubscribers(undefined)).toEqual([]);
  expect(stoppedSubscribers(health())).toEqual([]);
});

test("stoppedSubscribers lists each stopped subscriber with its error and Fact", () => {
  const stopped = { "manager:development": { error: "boom", fact_id: 7 }, other: { error: "bang", fact_id: 9 } };
  expect(stoppedSubscribers(health({ stopped }))).toEqual([
    { name: "manager:development", error: "boom", factId: 7 },
    { name: "other", error: "bang", factId: 9 },
  ]);
});

test("sweepFailingBanner is null while sweeps are ok, or failing for 30 minutes or less", () => {
  expect(sweepFailingBanner(undefined, NOW)).toBeNull();
  expect(sweepFailingBanner(health(), NOW)).toBeNull();
  const recovered = {
    last_ok_at: "2026-11-28T09:50:00Z",
    last_error: "gh: 502",
    last_error_at: "2026-11-28T08:00:00Z",
    failing_since: null,
  };
  expect(sweepFailingBanner(health({ sweep: recovered }), NOW)).toBeNull();
  const recent = {
    last_ok_at: null,
    last_error: "gh: 502",
    last_error_at: "2026-11-28T09:50:00Z",
    failing_since: "2026-11-28T09:30:00Z",
  };
  expect(sweepFailingBanner(health({ sweep: recent }), NOW)).toBeNull();
});

test("sweepFailingBanner shows a sweep failing for more than 30 minutes, whatever its last ok sweep", () => {
  const sweep = {
    last_ok_at: "2026-11-28T09:00:00Z",
    last_error: "gh: 502",
    last_error_at: "2026-11-28T09:55:00Z",
    failing_since: "2026-11-28T09:29:00Z",
  };
  const since = new Date("2026-11-28T09:29:00Z").toLocaleString();
  expect(sweepFailingBanner(health({ sweep }), NOW)).toBe(`GitHub sweep failing since ${since}: gh: 502`);
});

test("drainingBanner shows only while a restart drains", () => {
  expect(drainingBanner(undefined)).toBeNull();
  expect(drainingBanner(health())).toBeNull();
  expect(drainingBanner(health({ draining: true }))).toBe("Restart waiting for running Sessions to finish");
});
