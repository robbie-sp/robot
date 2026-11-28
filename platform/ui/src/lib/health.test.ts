import { expect, test } from "vitest";
import type { HealthOut } from "../client";
import { stoppedSubscribers, sweepFailingBanner } from "./health";

function health(overrides: Partial<HealthOut> = {}): HealthOut {
  return {
    stopped: {},
    sweep: { last_ok_at: null, last_error: null, last_error_at: null },
    sessions: [],
    ...overrides,
  };
}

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

test("sweepFailingBanner is null without an error, or within 30 minutes of the last ok sweep", () => {
  expect(sweepFailingBanner(undefined)).toBeNull();
  expect(sweepFailingBanner(health())).toBeNull();
  const sweep = { last_ok_at: "2026-11-28T09:00:00Z", last_error: "gh: 502", last_error_at: "2026-11-28T09:30:00Z" };
  expect(sweepFailingBanner(health({ sweep }))).toBeNull();
  const recovered = { last_ok_at: "2026-11-28T11:00:00Z", last_error: "gh: 502", last_error_at: "2026-11-28T10:00:00Z" };
  expect(sweepFailingBanner(health({ sweep: recovered }))).toBeNull();
});

test("sweepFailingBanner shows a sweep failing more than 30 minutes after the last ok sweep", () => {
  const sweep = { last_ok_at: "2026-11-28T09:00:00Z", last_error: "gh: 502", last_error_at: "2026-11-28T09:31:00Z" };
  const since = new Date("2026-11-28T09:00:00Z").toLocaleString();
  expect(sweepFailingBanner(health({ sweep }))).toBe(`GitHub sweep failing since ${since}: gh: 502`);
});

test("sweepFailingBanner shows a sweep that has never succeeded", () => {
  const sweep = { last_ok_at: null, last_error: "gh: 502", last_error_at: "2026-11-28T09:00:00Z" };
  const since = new Date("2026-11-28T09:00:00Z").toLocaleString();
  expect(sweepFailingBanner(health({ sweep }))).toBe(`GitHub sweep failing since ${since}: gh: 502`);
});
