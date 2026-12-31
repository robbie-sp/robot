import { expect, type Page } from "@playwright/test";
import type { ProjectOut } from "../src/client";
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
  const drawn = page.locator("figure.diagram img").first();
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

test("note of a request held for trust", async ({ page }) => {
  await page.goto("/#/inbox/6");
  await expect(page.getByRole("heading", { name: /^Held for trust:/ })).toBeVisible();
  await page.screenshot({ path: `visual-record/${label()}/held-for-trust.png` });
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

test("projects with the finished ones", async ({ page }) => {
  test.skip(label() === "before", "The base lists every Project together.");
  await page.goto("/#/projects/1");
  await page.getByRole("button", { name: "Show done and abandoned" }).click();
  await expect(page.getByRole("link", { name: "Skill testing" })).toBeVisible();
  await expect(page.getByText("Rank 1")).toBeVisible();
  await page.screenshot({ path: `visual-record/${label()}/projects-finished.png` });
});

test("pausing a project", async ({ page }) => {
  test.skip(label() === "before", "The base has no pause.");
  await page.route("**/api/projects/1/pause", (route) => route.fulfill({ json: {} }));
  await page.goto("/#/projects/1");
  const paused = page.waitForRequest("**/api/projects/1/pause");
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  expect((await paused).method()).toBe("POST");
});

test("a paused project", async ({ page }) => {
  test.skip(label() === "before", "The base has no pause.");
  await page.goto("/#/projects/3");
  await expect(page.getByText("No Step or Task starts until you unpause this Project.")).toBeVisible();
  const unpaused = page.waitForRequest("**/api/projects/3/unpause");
  await page.route("**/api/projects/3/unpause", (route) => route.fulfill({ json: {} }));
  await page.screenshot({ path: `visual-record/${label()}/project-paused.png` });
  await page.getByRole("button", { name: "Unpause" }).click();
  expect((await unpaused).method()).toBe("POST");
});

/** Serve the first three Projects in an order that ranking one changes, as Core does. */
async function serveRanking(page: Page) {
  const projects = fixtures["/api/projects"] as ProjectOut[];
  let ranked = projects.slice(0, 3);
  await page.route("**/api/projects", (route) =>
    route.fulfill({ json: ranked.map((project, index) => ({ ...project, rank: index + 1 })) }),
  );
  await page.route("**/api/projects/*/rank", (route) => {
    const id = Number(new URL(route.request().url()).pathname.split("/")[3]);
    const { rank } = route.request().postDataJSON() as { rank: number };
    const others = ranked.filter((project) => project.id !== id);
    ranked = others.toSpliced(rank - 1, 0, ...ranked.filter((project) => project.id === id));
    return route.fulfill({ json: {} });
  });
}

const FIXES = "Random fixes";
const AUTONOMOUS = "Autonomous Development between the design and the pull request";
const STANDARDS = "Standards and Skills foundation";

test("ranking projects", async ({ page }) => {
  test.skip(label() === "before", "The base has no ranking.");
  await serveRanking(page);
  await page.goto("/#/projects");
  const titles = page.locator(".card.project .t");
  await expect(titles).toHaveText([STANDARDS, AUTONOMOUS, FIXES]);

  await page.getByRole("button", { name: `Move ${FIXES} up` }).click();
  await expect(titles).toHaveText([STANDARDS, FIXES, AUTONOMOUS]);
  await expect(page.getByRole("button", { name: `Move ${FIXES} up` })).toBeFocused();
  expect(page.url()).toMatch(/#\/projects$/);

  await page.keyboard.press("Enter");
  await expect(titles).toHaveText([FIXES, STANDARDS, AUTONOMOUS]);
  await expect(page.getByRole("button", { name: `Move ${FIXES} down` })).toBeFocused();

  await titles.first().click();
  await expect(page).toHaveURL(/#\/projects\/3$/);
});

test.describe("a refused move", () => {
  // Skipped here, not in the test: a skipped test still checks the errors it expects.
  test.skip(label() === "before", "The base has no ranking.");
  test.use({ expectedErrors: ["Failed to load resource: the server responded with a status of 422 (Unprocessable Entity)"] });

  test("shows why and keeps the order", async ({ page }) => {
    await page.route("**/api/projects/*/rank", (route) =>
      route.fulfill({ status: 422, json: { detail: "project 2 is done, not active" } }),
    );
    await page.goto("/#/projects");
    await page.getByRole("button", { name: `Move ${AUTONOMOUS} up` }).click();
    await expect(page.getByRole("alert")).toHaveText("project 2 is done, not active");
    await expect(page.locator(".card.project .t")).toHaveText([STANDARDS, AUTONOMOUS, FIXES]);
    await expect(page.getByRole("button", { name: `Move ${AUTONOMOUS} up` })).toBeEnabled();
    await page.screenshot({ path: `visual-record/${label()}/projects-move-refused.png` });
  });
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
  await expect(page.locator(".prose table").first()).toBeVisible();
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

async function openDocument(page: Page) {
  await page.setViewportSize({ width: 1400, height: 900 });
  await page.goto("/#/projects/1");
  await page.getByText("project_design").click();
}

const wideTable = (page: Page) => page.locator(".tablewrap").filter({ hasText: "Column 10" });
const largeDiagram = (page: Page) => page.locator("figure.diagram").nth(2);

test("expanded table", async ({ page }) => {
  await openDocument(page);
  const block = wideTable(page);
  await block.scrollIntoViewIfNeeded();
  if (label() === "before") {
    await block.screenshot({ path: `visual-record/${label()}/expanded-table.png` });
    return;
  }
  const open = block.getByRole("button", { name: "Expand table" });
  await open.click();
  const dialog = page.getByRole("dialog", { name: "Table" });
  await expect(dialog).toBeVisible();
  const area = dialog.locator(".expanded-body");
  expect(await area.evaluate((el) => el.scrollWidth > el.clientWidth && el.scrollHeight > el.clientHeight)).toBe(true);
  await area.evaluate((el) => el.scrollTo(300, 200));
  expect(await area.evaluate((el) => el.scrollLeft)).toBeGreaterThan(0);
  const header = dialog.locator("th").first();
  const top = await header.evaluate((el) => el.getBoundingClientRect().top);
  expect(top).toBeLessThan(120);
  await page.screenshot({ path: `visual-record/${label()}/expanded-table.png` });
  // The page behind cannot be tabbed into.
  for (let i = 0; i < 6; i++) {
    await page.keyboard.press("Tab");
    expect(await page.evaluate(() => document.activeElement === document.body || document.activeElement?.closest("dialog") != null)).toBe(true);
  }
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(open).toBeFocused();
  await open.click();
  await dialog.getByRole("button", { name: "Close" }).click();
  await expect(dialog).toHaveCount(0);
  await expect(open).toBeFocused();
});

test("expanded diagram", async ({ page }) => {
  await openDocument(page);
  const figure = largeDiagram(page);
  await figure.scrollIntoViewIfNeeded();
  if (label() === "before") {
    await figure.screenshot({ path: `visual-record/${label()}/expanded-diagram.png` });
    return;
  }
  await expect(figure.locator("img")).toHaveJSProperty("complete", true);
  const open = figure.getByRole("button", { name: "Expand diagram" });
  await open.click();
  const dialog = page.getByRole("dialog", { name: "Diagram" });
  await expect(dialog).toBeVisible();
  const image = dialog.locator("img");
  await expect(image).toHaveJSProperty("complete", true);
  expect(await dialog.getAttribute("data-line-start")).toBe(await figure.getAttribute("data-line-start"));
  expect(await dialog.getAttribute("data-line-end")).toBe(await figure.getAttribute("data-line-end"));
  const width = () => image.evaluate((el) => el.getBoundingClientRect().width);
  const fitted = await width();
  await page.screenshot({ path: `visual-record/${label()}/expanded-diagram.png` });
  await dialog.getByRole("button", { name: "Zoom in" }).click();
  await expect.poll(width).toBeGreaterThan(fitted);
  const area = dialog.locator(".expanded-body");
  expect(await area.evaluate((el) => el.scrollWidth > el.clientWidth)).toBe(true);
  await page.keyboard.press("-");
  await expect.poll(width).toBeLessThan(await image.evaluate((el: HTMLImageElement) => el.naturalWidth));
  await dialog.getByRole("button", { name: "Fit" }).click();
  await expect.poll(width).toBeCloseTo(fitted, 0);
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(open).toBeFocused();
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

test("task description", async ({ page }) => {
  await page.goto("/#/tasks/2");
  await expect(page.getByRole("heading", { name: "Markdown for Task descriptions" })).toBeVisible();
  const text = page.locator(".prose").first();
  if (label() === "after") {
    await expect(text.locator("li")).toHaveCount(2);
    await expect(text.locator("table")).toBeVisible();
    await expect(text.locator("pre code span").first()).toBeVisible();
    await expect(text.locator("p").first().locator("br")).toHaveCount(2);
    await expect(text.locator("a[href$='context/specification.md']")).toHaveAttribute("href", "https://github.com/robbie-sp/robot/blob/main/context/specification.md");
    await expect(text.getByText("<script>alert(1)</script>")).toBeVisible();
    await expect(text.locator("script")).toHaveCount(0);
  }
  await page.screenshot({ path: `visual-record/${label()}/task-description.png`, fullPage: true });
});

test("project goal", async ({ page }) => {
  await page.goto("/#/projects/1");
  await expect(page.getByRole("heading", { name: "Standards and Skills foundation" })).toBeVisible();
  if (label() === "after") {
    const goal = page.locator(".prose").first();
    await expect(goal.locator("li")).toHaveCount(3);
    await expect(goal.locator("strong")).toHaveText("process");
    await expect(goal.locator("br").first()).toBeAttached();
    await expect(goal.getByText("**process**")).toHaveCount(0);
  }
  await page.screenshot({ path: `visual-record/${label()}/project-goal.png` });
});

test("step result", async ({ page }) => {
  await page.goto("/#/tasks/2");
  await expect(page.getByRole("heading", { name: "Steps" })).toBeVisible();
  for (const result of await page.locator("details > summary", { hasText: /^Result$/ }).all()) {
    await result.click();
  }
  if (label() === "after") {
    const first = page.locator("details", { hasText: "Built it." }).first();
    await expect(first.locator("table")).toBeVisible();
    await first.getByText("Full result").click();
    await expect(first.locator("pre code span").first()).toBeVisible();
    // A fence in a summary does not end the JSON block early: the full result still holds the closing text.
    const fenced = page.locator("details", { hasText: "A fence:" }).first();
    await fenced.getByText("Full result").click();
    await expect(fenced.locator("pre").last()).toContainText("after it.");
    await expect(page.locator("pre.json")).toHaveCount(0);
  }
  await page.screenshot({ path: `visual-record/${label()}/step-result.png`, fullPage: true });
});

test("no diagram, no Mermaid request on the project page", async ({ page }) => {
  const urls: string[] = [];
  page.on("request", (request) => urls.push(request.url()));
  await page.goto("/#/projects/1");
  await expect(page.getByRole("heading", { name: "Standards and Skills foundation" })).toBeVisible();
  await page.waitForLoadState("networkidle");
  expect(urls.filter((url) => /node_modules|\.vite\/deps/.test(url) && /mermaid/i.test(url))).toEqual([]);
});
