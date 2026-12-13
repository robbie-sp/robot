import { beforeEach, expect, test, vi } from "vitest";
import { loadRepository, resetRepository } from "./client";

const checkout = { url: "https://github.com/a/b", ref: "main" };

beforeEach(resetRepository);

test("a loaded repository is fetched once", async () => {
  const fetcher = vi.fn().mockResolvedValue(checkout);
  expect(await loadRepository(fetcher)).toEqual(checkout);
  expect(await loadRepository(fetcher)).toEqual(checkout);
  expect(fetcher).toHaveBeenCalledTimes(1);
});

test("a failed request is undefined and is retried next time", async () => {
  const fetcher = vi.fn().mockRejectedValueOnce(new Error("down")).mockResolvedValue(checkout);
  expect(await loadRepository(fetcher)).toBeUndefined();
  expect(await loadRepository(fetcher)).toEqual(checkout);
  expect(fetcher).toHaveBeenCalledTimes(2);
});
