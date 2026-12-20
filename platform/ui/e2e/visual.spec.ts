import { expect, type Page } from "@playwright/test";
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

/** The valid diagram is drawn and the invalid one shows its error. Skipped on the base, which draws none. */
async function expectDiagrams(page: Page) {
  if (label() === "before") {
    return;
  }
  const drawn = page.locator("figure.diagram img");
  await expect(drawn).toBeVisible();
  await expect(drawn).toHaveJSProperty("complete", true);
  expect(await drawn.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0);
  await expect(page.getByRole("alert")).toBeVisible();
}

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
  await page.setViewportSize({ width: 1400, height: 900 });
  await page.goto("/#/projects/1");
  await page.getByText("project_design").click();
  const options = page.locator(".prose").getByText("Options");
  await expect(options).toBeVisible();
  await options.scrollIntoViewIfNeeded();
  await expectDiagrams(page);
  await expect(page.locator("body > [id^=d]")).toHaveCount(0);
  await expect(page.locator(".prose table")).toBeVisible();
  await page.screenshot({ path: `visual-record/${label()}/documents.png`, fullPage: true });
  if (label() === "before") {
    return;
  }
  await page.setViewportSize({ width: 800, height: 900 });
  await page.screenshot({ path: `visual-record/${label()}/documents-narrow.png` });
  await page.getByText("Outline", { exact: true }).click();
  await page.screenshot({ path: `visual-record/${label()}/documents-narrow-open.png` });
});

test("outline navigation", async ({ page }) => {
  test.skip(label() === "before", "The base has no outline.");
  await page.setViewportSize({ width: 1400, height: 900 });
  await page.goto("/#/projects/1");
  await page.getByText("project_design").click();
  const outline = page.locator(".outline");
  await expect(outline).toBeVisible();
  await page.locator(".det").evaluate((el) => el.scrollTo(0, 700));
  await expect(outline).toBeInViewport();
  await page.screenshot({ path: `visual-record/${label()}/documents-outline.png` });
  await outline.getByRole("button", { name: "Overview" }).nth(1).click();
  const heading = page.locator("h2#overview-1");
  await expect(heading).toBeInViewport();
  await expect(heading).toBeFocused();
  expect(page.url()).toMatch(/#\/projects\/1$/);
});

test("note body", async ({ page }) => {
  await page.goto("/#/inbox");
  await page.getByText("Review the reading design").click();
  await expect(page.getByText("Options")).toBeVisible();
  await expectDiagrams(page);
  await page.screenshot({ path: `visual-record/${label()}/note-body.png`, fullPage: true });
});

test("no diagram, no Mermaid request", async ({ page }) => {
  const urls: string[] = [];
  page.on("request", (request) => urls.push(request.url()));
  await page.goto("/#/inbox/4");
  await expect(page.getByRole("heading", { name: /^Flag:/ })).toBeVisible();
  await page.waitForLoadState("networkidle");
  expect(urls.filter((url) => /node_modules|\.vite\/deps/.test(url) && /mermaid/i.test(url))).toEqual([]);
});
