import { expect } from "@playwright/test";
import { test } from "./console-errors";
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
    if (typeof body === "string") {
      return route.fulfill({ body, contentType: "text/markdown" });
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

test("flag note", async ({ page }) => {
  await page.goto("/#/inbox/4");
  await expect(page.getByRole("heading", { name: /^Flag:/ })).toBeVisible();
  await page.screenshot({ path: `visual-record/${label()}/flag-note.png` });
});

test("make a task from a flag note", async ({ page }) => {
  await page.goto("/#/inbox/4");
  await page.getByRole("button", { name: "Make a Task" }).click();
  await expect(page.getByText("New Task")).toBeVisible();
  await page.screenshot({ path: `visual-record/${label()}/make-a-task.png` });
});

test("raise note on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await page.goto("/#/inbox");
  await page.getByRole("button", { name: "+ Raise note" }).click();
  await page.getByPlaceholder("What do you want done?").fill("Fix the Raise note dialog");
  await page.screenshot({ path: `visual-record/${label()}/raise-note-phone.png` });
  await expect(page.getByRole("button", { name: "Raise", exact: true })).toBeInViewport({ ratio: 1 });
});

test("projects", async ({ page }) => {
  await page.goto("/#/projects");
  await expect(page.getByText("Standards and Skills foundation").first()).toBeVisible();
  await page.screenshot({ path: `visual-record/${label()}/projects.png` });
});

test("documents", async ({ page }) => {
  await page.goto("/#/projects/1");
  await page.getByText("project_design").click();
  await expect(page.getByText("Options")).toBeVisible();
  await page.getByText("Options").scrollIntoViewIfNeeded();
  await page.screenshot({ path: `visual-record/${label()}/documents.png`, fullPage: true });
});

test("note body", async ({ page }) => {
  await page.goto("/#/inbox");
  await page.getByText("Review the reading design").click();
  await expect(page.getByText("Options")).toBeVisible();
  await page.screenshot({ path: `visual-record/${label()}/note-body.png`, fullPage: true });
});
