import { expect, test } from "@playwright/test";
import { fixtures } from "./fixtures";
import { label } from "./label";

test.beforeEach(async ({ page }) => {
  // Accept the live-update socket without a server behind it, so nothing reaches Core.
  await page.routeWebSocket("**/api/ws", () => {});
  await page.route("**/api/**", (route) => {
    const path = new URL(route.request().url()).pathname + new URL(route.request().url()).search;
    const body = fixtures[path];
    if (body === undefined) {
      return route.fulfill({ status: 404, json: { detail: `no fixture for ${path}` } });
    }
    return route.fulfill({ json: body });
  });
});

test("inbox", async ({ page }) => {
  await page.goto("/#/inbox");
  await expect(page.getByRole("heading", { name: "Inbox" })).toBeVisible();
  await expect(page.getByText("Approve the merge of Task 3")).toBeVisible();
  await page.screenshot({ path: `visual-record/${label()}/inbox.png` });
});

test("projects", async ({ page }) => {
  await page.goto("/#/projects");
  await expect(page.getByText("Standards and Skills foundation").first()).toBeVisible();
  await page.screenshot({ path: `visual-record/${label()}/projects.png` });
});
