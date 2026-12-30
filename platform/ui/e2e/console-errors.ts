import { expect, test as base } from "@playwright/test";
import type { ConsoleMessage } from "@playwright/test";

// The part of Playwright's Page the helper needs, so a test can fake it.
type Listenable = {
  on(event: "console", handler: (message: ConsoleMessage) => void): unknown;
  on(event: "pageerror", handler: (error: Error) => void): unknown;
};

// Returns a live array that fills with the text of each console error and the message of each uncaught error.
export function collectPageErrors(page: Listenable): string[] {
  const errors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  page.on("pageerror", (error) => errors.push(error.message));
  return errors;
}

// A test that fails when its page logs a console error or throws.
// A test that expects the browser to log a failed request (a 4xx it mocks) lists its text in `expectedErrors`.
export const test = base.extend<{ pageErrors: void; expectedErrors: string[] }>({
  expectedErrors: [[], { option: true }],
  pageErrors: [
    async ({ page, expectedErrors }, use) => {
      const errors = collectPageErrors(page);
      await use();
      expect(
        errors.filter((text) => !expectedErrors.some((expected) => text.includes(expected))),
        "page logged errors",
      ).toEqual([]);
    },
    { auto: true },
  ],
});
