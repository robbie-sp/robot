import { expect, test } from "vitest";
import { responseOrder } from "./responseOrder";

test("a response older than the one shown is dropped", () => {
  const order = responseOrder();
  const first = order.issue();
  const second = order.issue();
  expect(order.succeeded(second)).toBe(true);
  expect(order.succeeded(first)).toBe(false);
});

test("an older response is shown while the newer request is still out", () => {
  const order = responseOrder();
  const first = order.issue();
  order.issue();
  expect(order.succeeded(first)).toBe(true);
});

test("a failed request does not discard an older one that succeeds after it", () => {
  const order = responseOrder();
  const first = order.issue();
  const second = order.issue();
  expect(order.failed(second)).toBe(true);
  expect(order.succeeded(first)).toBe(true);
});

test("a failure older than the response shown is dropped", () => {
  const order = responseOrder();
  const first = order.issue();
  order.succeeded(order.issue());
  expect(order.failed(first)).toBe(false);
});

test("nothing issued before forgetting is shown", () => {
  const order = responseOrder();
  const first = order.issue();
  order.forget();
  expect(order.succeeded(first)).toBe(false);
  expect(order.failed(first)).toBe(false);
  expect(order.succeeded(order.issue())).toBe(true);
});
